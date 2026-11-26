from django.urls import path
from .views import CategoryList, ProductList, OrderCreate, OrderPay, SignUpView, SignInView, LogoutView, ForgotPasswordView ,ResetPasswordView, VerifyEmailView

urlpatterns = [
    path("api/products/", ProductList.as_view()),
    path("api/orders/", OrderCreate.as_view()),
    path("api/orders/<int:pk>/pay/", OrderPay.as_view()),
    path("api/categories/", CategoryList.as_view(), name="category-list"),
    path("api/auth/signup/",SignUpView.as_view(), name="auth-signup"),
    path("api/auth/verify-email/", VerifyEmailView.as_view(), name="auth-verify-email"),
    path("api/auth/signin/",SignInView.as_view(), name="auth-signin"),
    path("api/auth/logout/",LogoutView.as_view(), name="auth-logout"),
    path("api/auth/forgot-password/",ForgotPasswordView.as_view(), name="auth-forgot-password"),
    path("api/auth/reset-password/",ResetPasswordView.as_view(), name="auth-reset-password"),
]