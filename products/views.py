
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import login, logout, authenticate
from django.contrib.auth.models import User
from django.contrib.auth.decorators import login_required

from .models import Product, Order, OrderItem


# Homepage
def product_list(request):
    products = Product.objects.all()
    return render(request, 'products/product_list.html', {
        'products': products
    })


# Add to Cart
def add_to_cart(request, product_id):
    cart = request.session.get('cart', {})
    product_id = str(product_id)
    cart[product_id] = cart.get(product_id, 0) + 1
    request.session['cart'] = cart
    return redirect('/')


# View Cart
def view_cart(request):
    cart = request.session.get('cart', {})
    products = Product.objects.filter(id__in=cart.keys())
    total = 0

    for product in products:
        product.quantity = cart[str(product.id)]
        product.subtotal = product.price * product.quantity
        total += product.subtotal

    return render(request, 'products/cart.html', {
        'products': products,
        'total': total
    })


# Update Quantity
def update_cart(request, product_id):
    cart = request.session.get('cart', {})
    product_id = str(product_id)

    if product_id in cart:
        cart[product_id] += 1

    request.session['cart'] = cart
    return redirect('/cart/')


# Remove Product
def remove_from_cart(request, product_id):
    cart = request.session.get('cart', {})
    product_id = str(product_id)

    if product_id in cart:
        del cart[product_id]

    request.session['cart'] = cart
    return redirect('/cart/')


# Checkout
@login_required(login_url='customer_login')
def checkout(request):
    cart = request.session.get('cart', {})
    products = Product.objects.filter(id__in=cart.keys())
    total = 0

    for product in products:
        quantity = cart[str(product.id)]
        total += product.price * quantity

    if request.method == 'POST':
        name = request.POST.get('customer_name')
        mobile = request.POST.get('mobile')
        address = request.POST.get('address')

        if name and mobile and address and products.exists():
            order = Order.objects.create(
                user=request.user,
                customer_name=name,
                mobile=mobile,
                address=address,
                total_amount=total,
                status='Pending'
            )

            for product in products:
                quantity = cart[str(product.id)]

                OrderItem.objects.create(
                    order=order,
                    product=product,
                    quantity=quantity,
                    price=product.price
                )

            request.session['cart'] = {}
            return render(request, 'products/order_success.html')

    return render(request, 'products/checkout.html', {
        'products': products,
        'total': total
    })


# Category Filter
def category_products(request, category_name):
    products = Product.objects.filter(category=category_name)

    return render(request, 'products/product_list.html', {
        'products': products
    })


# Product Details
def product_detail(request, product_id):
    product = get_object_or_404(Product, id=product_id)

    return render(request, 'products/product_detail.html', {
        'product': product
    })


# Customer Login
def customer_login(request):
    if request.user.is_authenticated:
        return redirect('/')

    if request.method == 'POST':
        username = request.POST.get('username')
        password = request.POST.get('password')

        user = authenticate(
            request,
            username=username,
            password=password
        )

        if user is not None:
            login(request, user)
            return redirect('/')

        return render(request, 'products/login.html', {
            'error': 'Invalid username or password'
        })

    return render(request, 'products/login.html')


# Customer Signup
def customer_signup(request):
    if request.user.is_authenticated:
        return redirect('/')

    if request.method == 'POST':
        username = request.POST.get('username')
        email = request.POST.get('email')
        password = request.POST.get('password')

        if not username or not email or not password:
            return render(request, 'products/signup.html', {
                'error': 'Please fill all fields'
            })

        if User.objects.filter(username=username).exists():
            return render(request, 'products/signup.html', {
                'error': 'Username already exists'
            })

        User.objects.create_user(
            username=username,
            email=email,
            password=password
        )

        return redirect('customer_login')

    return render(request, 'products/signup.html')


# Customer Logout
def customer_logout(request):
    logout(request)
    return redirect('/')


# My Orders
@login_required(login_url='customer_login')
def my_orders(request):
    orders = Order.objects.filter(
        user=request.user
    ).prefetch_related(
        'items__product'
    ).order_by('-created_at')

    return render(request, 'products/my_orders.html', {
        'orders': orders
    })


# Order Tracking
@login_required(login_url='customer_login')
def track_order(request, order_id):
    order = get_object_or_404(
        Order,
        id=order_id,
        user=request.user
    )

    return render(request, 'products/track_order.html', {
        'order': order
    })
