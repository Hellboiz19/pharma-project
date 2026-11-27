from rest_framework import serializers
from .models import Product, Order, OrderItem, Category
from django.contrib.auth import authenticate, get_user_model
from django.contrib.auth.password_validation import validate_password
from django.contrib.auth.tokens import default_token_generator
from django.core.exceptions import ValidationError as DjangoValidationError
from django.utils.encoding import force_str
from django.utils.http import urlsafe_base64_decode

User = get_user_model()

class CategorySerializer(serializers.ModelSerializer):

    class Meta:
        model = Category
        fields = ["id", "name", "description"]

class ProductSerializer(serializers.ModelSerializer):
    class Meta:
        model = Product
        fields = '__all__'

class OrderItemInputSerializer(serializers.Serializer):
    productID = serializers.IntegerField()
    quantity = serializers.IntegerField(min_value=1)


class OrderCreateSerializer(serializers.Serializer):
    customer_name = serializers.CharField(max_length=255)
    customer_email = serializers.EmailField()
    customer_phone = serializers.CharField(max_length=20)
    delivery_method = serializers.ChoiceField(
        choices=Order.DELIVERY_CHOICES,
        default="pickup"
    )

    delivery_address = serializers.CharField(
        required=False,
        allow_blank=True
    )
    payment_method = serializers.ChoiceField(
        choices=[
            ("card", "Carta"),
            ("cash", "Contanti"),
        ],
        default="card"
    )

    items = OrderItemInputSerializer(many=True, allow_empty=False)


class OrderItemSerializer(serializers.ModelSerializer):
    name = serializers.CharField(
        source="product.name",
        read_only=True
    )
    class Meta:
        model = OrderItem
        fields = ["name", "unit_price", "quantity"]


class OrderSerializer(serializers.ModelSerializer):
    items = OrderItemSerializer(many=True, read_only=True)
 
    class Meta:
        model = Order
        fields = [
            "id",
            "customer_name",
            "customer_email",
            "customer_phone",
            "delivery_method",
            "delivery_address",
            "shipping_cost",
            "discount_amount",
            "status",
            "order_status",
            "delivery_status",
            "payment_method",
            "total",
            "transaction_id",
            "created_at",
            "items",
        ]


class SignUpSerializer(serializers.ModelSerializer):
    password = serializers.CharField(
        write_only=True,
        validators=[validate_password]
    )

    password_confirm = serializers.CharField(write_only=True)

    class Meta:
        model = User
        fields = [
            "id",
            "username",
            "email",
            "password",
            "password_confirm",
        ]

    def validate_email(self, value):
        if User.objects.filter(email__iexact=value).exists():
            raise serializers.ValidationError(
                "Questa email è già registrata."
            )

        return value

    def validate(self, attrs):
        if attrs["password"] != attrs["password_confirm"]:
            raise serializers.ValidationError({
                "password_confirm": "Le password non coincidono."
            })

        return attrs

    def create(self, validated_data):
        password = validated_data.pop("password")
        validated_data.pop("password_confirm")

        user = User(**validated_data, is_active=False)
        user.set_password(password)
        user.save()

        return user


class SignInSerializer(serializers.Serializer):
    identifier = serializers.CharField()
    password = serializers.CharField(write_only=True)

    def validate(self, attrs):
        identifier = attrs["identifier"]
        password = attrs["password"]

        # Accesso tramite email oppure username
        if "@" in identifier:
            users = User.objects.filter(email__iexact=identifier)

            if users.count() != 1:
                raise serializers.ValidationError(
                    "Credenziali non valide."
                )

            username = users.first().username
        else:
            username = identifier

        user = authenticate(
            request=self.context.get("request"),
            username=username,
            password=password,
        )

        if user is None:
            raise serializers.ValidationError(
                "Credenziali non valide."
            )

        attrs["user"] = user

        return attrs


class ForgotPasswordSerializer(serializers.Serializer):
    email = serializers.EmailField()


class ResetPasswordSerializer(serializers.Serializer):
    uid = serializers.CharField()
    token = serializers.CharField()
    new_password = serializers.CharField(
        write_only=True,
        validators=[validate_password]
    )
    password_confirm = serializers.CharField(write_only=True)

    def validate(self, attrs):
        if attrs["new_password"] != attrs["password_confirm"]:
            raise serializers.ValidationError({
                "password_confirm": "Le password non coincidono."
            })

        try:
            user_id = force_str(
                urlsafe_base64_decode(attrs["uid"])
            )

            user = User.objects.get(pk=user_id)

        except (TypeError, ValueError, OverflowError, User.DoesNotExist):
            raise serializers.ValidationError(
                "Il link di recupero non è valido."
            )

        if not default_token_generator.check_token(
            user,
            attrs["token"]
        ):
            raise serializers.ValidationError(
                "Il link è scaduto oppure non è valido."
            )

        try:
            validate_password(attrs["new_password"], user=user)
        except DjangoValidationError as error:
            raise serializers.ValidationError({
                "new_password": list(error.messages)
            })

        attrs["user"] = user

        return attrs

    def create(self, validated_data):
        user = validated_data["user"]

        user.set_password(validated_data["new_password"])
        user.save(update_fields=["password"])

        return user
