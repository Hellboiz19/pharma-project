from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.tokens import default_token_generator
from django.core.mail import send_mail
from django.utils.encoding import force_bytes, force_str
from django.utils.http import urlsafe_base64_encode, urlsafe_base64_decode

from rest_framework import status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.authentication import TokenAuthentication
from rest_framework.authtoken.models import Token

import re
from decimal import Decimal

from django.db import transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone

from rest_framework.generics import ListAPIView
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import Product, Order, OrderItem,Category, Coupon
from .serializers import (
    CategorySerializer,
    ProductSerializer,
    OrderCreateSerializer,
    OrderSerializer,
    SignUpSerializer,
    SignInSerializer,
    ForgotPasswordSerializer,
    ResetPasswordSerializer,
)

User = get_user_model()

#Products

class ProductList(ListAPIView):
    queryset = Product.objects.all()
    serializer_class = ProductSerializer

#Categories

class CategoryList(ListAPIView):
    queryset = Category.objects.order_by("name")
    serializer_class = CategorySerializer

#OrderCreate


class OrderCreate(APIView):
    def post(self, request):
        serializer = OrderCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        delivery_method = data.get("delivery_method", "pickup")
        delivery_address = data.get("delivery_address", "").strip()
        payment_method = data["payment_method"]

        # Recupero il codice coupon inviato dal frontend
        coupon_code = str(
            request.data.get("coupon_code", "")
        ).strip()

        if payment_method == "cash" and delivery_method != "pickup":
            return Response(
                {
                    "error": (
                        "Il pagamento in contanti è disponibile "
                        "solo con il ritiro in farmacia."
                    )
                },
                status=400
            )

        if delivery_method == "home" and not delivery_address:
            return Response(
                {"error": "Inserisci l'indirizzo di spedizione."},
                status=400
            )

        shipping_cost = (
            Decimal("5.00")
            if delivery_method == "home"
            else Decimal("0.00")
        )

        quantities = {}

        for row in data["items"]:
            pid = row["productID"]
            quantities[pid] = quantities.get(pid, 0) + row["quantity"]

        with transaction.atomic():

            products = Product.objects.in_bulk(list(quantities.keys()))

            errors = []

            for pid, qty in quantities.items():
                product = products.get(pid)

                if product is None:
                    errors.append(f"Prodotto {pid} non trovato.")

                elif qty > product.quantity:
                    errors.append(
                        f"{product.name}: disponibili solo "
                        f"{product.quantity} pezzi."
                    )

            if errors:
                return Response({"errors": errors}, status=400)

            # Calcolo il subtotale dei prodotti
            subtotal = Decimal("0.00")

            for pid, qty in quantities.items():
                product = products[pid]
                subtotal += product.price * qty

            # Verifico il coupon, se inserito
            coupon = None
            discount_amount = Decimal("0.00")

            if coupon_code:
                coupon = Coupon.objects.select_for_update().filter(
                    code__iexact=coupon_code
                ).first()

                if coupon is None:
                    return Response(
                        {"error": "Coupon non valido."},
                        status=400
                    )

                now = timezone.now()

                if not coupon.active:
                    return Response(
                        {"error": "Questo coupon non è attivo."},
                        status=400
                    )

                if coupon.valid_from and now < coupon.valid_from:
                    return Response(
                        {"error": "Questo coupon non è ancora valido."},
                        status=400
                    )

                if coupon.valid_until and now > coupon.valid_until:
                    return Response(
                        {"error": "Questo coupon è scaduto."},
                        status=400
                    )

                if (
                    coupon.max_uses is not None
                    and coupon.used_count >= coupon.max_uses
                ):
                    return Response(
                        {"error": "Questo coupon ha raggiunto il limite di utilizzi."},
                        status=400
                    )

                if subtotal < coupon.min_order_amount:
                    return Response(
                        {
                            "error": (
                                f"L'importo minimo per utilizzare "
                                f"questo coupon è di "
                                f"{coupon.min_order_amount} €."
                            )
                        },
                        status=400
                    )

                if coupon.discount_value <= 0:
                    return Response(
                        {"error": "Valore del coupon non valido."},
                        status=400
                    )

                if coupon.discount_type == "percentage":

                    if coupon.discount_value > 100:
                        return Response(
                            {"error": "La percentuale dello sconto non può superare il 100%."},
                            status=400
                        )

                    discount_amount = (
                        subtotal * coupon.discount_value / Decimal("100")
                    ).quantize(Decimal("0.01"))

                elif coupon.discount_type == "fixed":
                    discount_amount = min(
                        coupon.discount_value,
                        subtotal
                    )

                else:
                    return Response(
                        {"error": "Tipo di sconto non valido."},
                        status=400
                    )

            # Creo l'ordine
            order = Order.objects.create(
                customer_name=data["customer_name"],
                customer_email=data["customer_email"],
                customer_phone=data["customer_phone"],
                delivery_method=delivery_method,
                delivery_address=(
                    delivery_address if delivery_method == "home" else ""
                ),
                shipping_cost=shipping_cost,
                payment_method=("contanti" if payment_method == "cash" else ""),
                coupon=coupon,
                discount_amount=discount_amount,
            )

            # Creo gli articoli dell'ordine
            for pid, qty in quantities.items():
                product = products[pid]

                OrderItem.objects.create(
                    order=order,
                    product=product,
                    unit_price=product.price,
                    quantity=qty,
                )

            # Totale finale: prodotti + spedizione - sconto
            order.total = subtotal + shipping_cost - discount_amount
            order.save()

        return Response(
            OrderSerializer(order).data,
            status=201
        )


#OrderPay

class OrderPay(APIView):

    def post(self, request, pk):

        # Recupero i dati della carta
        card_number = str(
            request.data.get("card_number", "")
        ).replace(" ", "")

        expiry = str(request.data.get("expiry", ""))
        cvv = str(request.data.get("cvv", ""))

        # Controllo numero carta: esattamente 16 cifre
        if not (card_number.isdigit() and len(card_number) == 16):
            return Response(
                {"error": "Il numero della carta deve contenere 16 cifre."},
                status=400
            )

        # Controllo scadenza: formato MM/AA
        if not re.fullmatch(r"(0[1-9]|1[0-2])/\d{2}", expiry):
            return Response(
                {"error": "Scadenza non valida. Usa il formato MM/AA."},
                status=400
            )

        # Controllo CVV: esattamente 3 cifre
        if not (cvv.isdigit() and len(cvv) == 3):
            return Response(
                {"error": "Il CVV deve contenere 3 cifre."},
                status=400
            )

        with transaction.atomic():

            order = get_object_or_404(
                Order.objects.select_for_update(),
                pk=pk
            )

            # Evito di pagare due volte lo stesso ordine
            if order.status == "paid":
                return Response(
                    {"error": "Questo ordine è già stato pagato."},
                    status=400
                )

            if order.payment_method == "contanti":
                return Response(
                    {"error": "Questo ordine è previsto per pagamento in contanti."},
                    status=400
                )

            coupon = None

            if order.coupon_id:
                coupon = Coupon.objects.select_for_update().get(
                    pk=order.coupon_id
                )

                if (
                    coupon.max_uses is not None
                    and coupon.used_count >= coupon.max_uses
                ):
                    return Response(
                        {"error": "Il coupon ha raggiunto il limite di utilizzi."},
                        status=400
                    )

            to_update = []

            # Controllo nuovamente la disponibilità dei prodotti
            for item in order.items.all():

                product = Product.objects.select_for_update().get(
                    pk=item.product_id
                )

                if item.quantity > product.quantity:
                    return Response(
                        {
                            "error": (
                                f"{item.product.name} non è più "
                                "disponibile nella quantità richiesta."
                            )
                        },
                        status=409
                    )

                to_update.append((product, item.quantity))

            # Aggiorno le quantità del magazzino
            for product, qty in to_update:
                product.quantity -= qty
                product.save()

            if coupon:
                coupon.used_count += 1
                coupon.save(update_fields=["used_count"])    

            # Confermo il pagamento simulato
            order.status = "paid"
            
            # Aggiorno lo stato dell'ordine
            order.order_status = "confirmed"

            order.payment_method = "carta (simulata)"
            order.card_last4 = card_number[-4:]
            order.transaction_id = f"SIM-{order.id:06d}"
            order.paid_at = timezone.now()

            order.save()

            return Response(
                OrderSerializer(order).data
            )

 #SignUp        

class SignUpView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = SignUpSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()

        # Generazione del link di verifica
        uid = urlsafe_base64_encode(force_bytes(user.pk))
        token = default_token_generator.make_token(user)

        verification_url = (
            f"{settings.FRONTEND_URL.rstrip('/')}"
            f"/verify-email?uid={uid}&token={token}"
        )

        if settings.DEBUG:

            # Durante lo sviluppo mostro SOLO il link pulito
            print("\n")
            print("=" * 60)
            print("LINK VERIFICA EMAIL - COPIA QUESTO")
            print("=" * 60)
            print(verification_url)
            print("=" * 60)
            print("\n")

        else:

            # In produzione invio la vera email
            message = (
                f"Ciao {user.username},\n\n"
                "Grazie per esserti registrato a Pharma.\n\n"
                "Per attivare il tuo account, conferma il tuo indirizzo email "
                "aprendo questo link:\n"
                f"{verification_url}\n\n"
                "Se non hai richiesto questa registrazione, ignora questa email."
            )

            send_mail(
                subject="Verifica email - Pharma",
                message=message,
                from_email=settings.DEFAULT_FROM_EMAIL,
                recipient_list=[user.email],
                fail_silently=False,
            )

        return Response(
            {
                "message": (
                    "Registrazione completata! "
                    "Controlla la tua email per attivare l'account."
                )
            },
            status=status.HTTP_201_CREATED
        )

#Verica email 
class VerifyEmailView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        uid = request.data.get("uid")
        token = request.data.get("token")

        if not uid or not token:
            return Response(
                {"error": "Link di verifica non valido."},
                status = status.HTTP_400_BAD_REQUEST
            )
        try:
            user_id = force_str(urlsafe_base64_decode(uid))
            user = User.objects.get(pk=user_id)

        except (TypeError, ValueError, OverflowError, User.DoesNotExist):
            return Response(
                {"error": "Link di verifica non valido."},
                status=status.HTTP_400_BAD_REQUEST
            )

        if not default_token_generator.check_token(user, token):
            return Response(
                {"error": "Link scaduto oppure non valido."},
                status=status.HTTP_400_BAD_REQUEST
            )

        if user.is_active:
            return Response(
                {"message": "Email già verificata. Puoi effettuare l'accesso."},
                status=status.HTTP_200_OK
            )

        user.is_active = True
        user.save(update_fields=["is_active"])

        return Response(
            {"message": "Email verificata correttamente! Ora puoi accedere."},
            status=status.HTTP_200_OK
        )




#SignIn

class SignInView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = SignInSerializer(
            data=request.data,
            context={"request": request}
        )

        serializer.is_valid(raise_exception=True)

        user = serializer.validated_data["user"]

        token, created = Token.objects.get_or_create(user=user)

        return Response(
            {
                "message": "Accesso effettuato.",
                "token": token.key,
                "user": {
                    "id": user.id,
                    "username": user.username,
                    "email": user.email,
                },
            },
            status=status.HTTP_200_OK
        )

#Logout    

class LogoutView(APIView):
    authentication_classes = [TokenAuthentication]
    permission_classes = [IsAuthenticated]

    def post(self, request):
        Token.objects.filter(user=request.user).delete()

        return Response(
            {"message": "Logout effettuato."},
            status=status.HTTP_200_OK
        )

#Forgot Password

class ForgotPasswordView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = ForgotPasswordSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        email = serializer.validated_data["email"]

        user = User.objects.filter(
            email__iexact=email,
            is_active=True
        ).first()

        if user:
            uid = urlsafe_base64_encode(force_bytes(user.pk))

            token = default_token_generator.make_token(user)

            reset_url = (
                f"{settings.FRONTEND_URL.rstrip('/')}"
                f"/reset-password?uid={uid}&token={token}"
            )

        if settings.DEBUG:
            print(f"\n>>> LINK RESET PASSWORD: {reset_url}\n")

        else:
            message = (
                f"Ciao {user.username},\n\n"
                "Hai richiesto di reimpostare la password.\n\n"
                f"Apri questo link per procedere:\n{reset_url}\n\n"
                "Se non hai richiesto tu questa operazione, "
                "ignora questa email."
            )

            send_mail(
                subject="Reimpostazione password - Pharma",
                message=message,
                from_email=settings.DEFAULT_FROM_EMAIL,
                recipient_list=[user.email],
                fail_silently=False,
            )

        return Response(
            {
                "message": (
                    "Se l'indirizzo email è registrato, "
                    "riceverai le istruzioni per reimpostare la password."
                )
            },
            status=status.HTTP_200_OK
        )

#Reset Password

class ResetPasswordView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = ResetPasswordSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        user = serializer.save()

        # Invalido i vecchi token di accesso
        Token.objects.filter(user=user).delete()

        return Response(
            {
                "message": "Password aggiornata correttamente."
            },
            status=status.HTTP_200_OK
        )