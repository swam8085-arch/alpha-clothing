
from django.urls import path
from . import views

urlpatterns = [
    path('', views.product_list, name='product_list'),

    path('add-to-cart/<int:product_id>/', views.add_to_cart, name='add_to_cart'),
    path('cart/', views.view_cart, name='view_cart'),
    path('update-cart/<int:product_id>/', views.update_cart, name='update_cart'),
    path('remove-from-cart/<int:product_id>/', views.remove_from_cart, name='remove_from_cart'),

    path('checkout/', views.checkout, name='checkout'),

    path('category/<str:category_name>/', views.category_products, name='category_products'),
    path('product/<int:product_id>/', views.product_detail, name='product_detail'),

    path('login/', views.customer_login, name='customer_login'),
    path('signup/', views.customer_signup, name='customer_signup'),
    path('logout/', views.customer_logout, name='customer_logout'),

    path('my-orders/', views.my_orders, name='my_orders'),
    path('track-order/<int:order_id>/', views.track_order, name='track_order'),

    path('payment/verify/', views.verify_razorpay_payment, name='verify_razorpay_payment'),
]
