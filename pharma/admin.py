from django.contrib import admin, messages
from django.db import transaction
from django.utils import timezone
from .models import Product, Order, OrderItem, Category, Coupon


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = ["productID", "name", "price", "quantity"]
    search_fields = ["name"]
    list_filter = ["quantity"]

@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ("name", "description")
    search_fields = ("name",)
    

class OrderItemInline(admin.TabularInline):
    model = OrderItem
    extra = 0

    fields = [
        "quantity",
        "unit_price",
        "subtotal",
    ]

    readonly_fields = [
        "quantity",
        "unit_price",
        "subtotal",
    ]

    can_delete = False

    @admin.display(description="Totale")
    def subtotal(self, obj):
        if obj.unit_price is None or obj.quantity is None:
            return "—"
    
        return f"{obj.unit_price * obj.quantity:.2f} €"

@admin.action(description="Conferma incasso contanti e aggiorna scorte")
def confirm_cash_payment(modeladmin, request, queryset):

    for selected_order in queryset:

        try:
            with transaction.atomic():

                order = Order.objects.select_for_update().get(
                    pk=selected_order.pk
                )

                if order.status != "pending":
                    raise ValueError("L'ordine non è in attesa di pagamento.")

                if order.payment_method != "contanti":
                    raise ValueError("L'ordine non prevede pagamento in contanti.")

                coupon = None

                if order.coupon_id:
                    coupon = Coupon.objects.select_for_update().get(
                        pk=order.coupon_id
                    )

                    if (
                        coupon.max_uses is not None
                        and coupon.used_count >= coupon.max_uses
                    ):
                        raise ValueError("Il coupon ha raggiunto il limite di utilizzi.")

                products_to_update = []

                # Verifica disponibilità prodotti
                for item in order.items.all():

                    product = Product.objects.select_for_update().get(
                        pk=item.product_id
                    )

                    if item.quantity > product.quantity:
                        raise ValueError(
                            f"{product.name}: disponibilità insufficiente. "
                            f"Disponibili: {product.quantity}."
                        )

                    products_to_update.append(
                        (product, item.quantity)
                    )

                # Aggiorna le scorte
                for product, quantity in products_to_update:
                    product.quantity -= quantity
                    product.save(update_fields=["quantity"])

                if coupon:
                    coupon.used_count += 1
                    coupon.save(update_fields=["used_count"])    

                # Conferma incasso
                order.status = "paid"
                order.order_status = "completed"
                order.delivery_status = "picked_up"
                
                order.paid_at = timezone.now()
                order.transaction_id = f"CASH-{order.id:06d}"

                order.save(
                    update_fields=[
                        "status",
                        "order_status",
                        "delivery_status",
                        "paid_at",
                        "transaction_id",
                    ]
                )

            messages.success(
                request,
                f"Incasso dell'ordine {order.id} registrato correttamente."
            )

        except ValueError as error:
            messages.error(
                request,
                f"Ordine {selected_order.id}: {error}"
            )


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = [
        "id",
        "customer_name",
        "customer_email",
        "delivery_method",
        "payment_method",
        "status",
        "order_status",
        "delivery_status",
        "total",
        "created_at",
    ]

    list_filter = ["status", "delivery_method", "payment_method", "created_at"]
    search_fields = ["customer_name", "customer_email"]
    
    readonly_fields = ["total", 
                        "created_at", 
                        "payment_method",
                        "card_last4",
                        "transaction_id",
                        "delivery_method",
                        "delivery_address",
                        "shipping_cost",
                        "created_at",
                        "paid_at"]

    inlines = [OrderItemInline]

    actions = [confirm_cash_payment]

    def save_model(self, request, obj, form, change):

        # Quando l'ordine è pronto
        if obj.order_status == "ready":

            if obj.delivery_method == "pickup":
                obj.delivery_status = "ready_for_pickup"

            elif obj.delivery_method == "home":
                obj.delivery_status = "ready_to_ship"

        # Quando il cliente ha ricevuto o ritirato l'ordine
        if obj.delivery_status in ["delivered", "picked_up"]:
            obj.order_status = "completed"

        super().save_model(request, obj, form, change)
#Coupon

@admin.register(Coupon)
class CouponAdmin(admin.ModelAdmin):
    list_display = (
        "code",
        "discount_type",
        "discount_value",
        "valid_from",
        "valid_until",
        "active",
        "used_count",
        "max_uses",
    )

    list_filter = ("discount_type", "active")

    search_fields = ("code",)

    readonly_fields = ("used_count",)

