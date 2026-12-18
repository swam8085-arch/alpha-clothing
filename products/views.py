
import json
import razorpay

from django.conf import settings
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import login, logout, authenticate
from django.contrib.auth.models import User
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.urls import reverse
from django.views.decorators.http import require_POST

from .models import Product, Order, OrderItem


# Razorpay Client
def get_razorpay_client():
    if not settings.RAZORPAY_KEY_ID or not settings.RAZORPAY_KEY_SECRET:
        raise ValueError("Razorpay API keys are not configured.")

    return razorpay.Client(
        auth=(
            settings.RAZORPAY_KEY_ID,
            settings.RAZORPAY_KEY_SECRET
        )
    )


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

    if not cart:
        return redirect('/cart/')

    products = Product.objects.filter(id__in=cart.keys())
    total = 0

    for product in products:
        quantity = cart.get(str(product.id), 0)
        if not isinstance(quantity, int) or quantity < 1:
            return redirect('/cart/')
        total += product.price * quantity

    if not products.exists():
        return redirect('/cart/')

    if request.method == 'POST':
        name = request.POST.get('customer_name', '').strip()
        mobile = request.POST.get('mobile', '').strip()
        address = request.POST.get('address', '').strip()

        if not name or not mobile or not address:
            return render(request, 'products/checkout.html', {
                'products': products,
                'total': total,
                'error': 'Please fill all fields.'
            })

        # Create unpaid local order
        order = Order.objects.create(
            user=request.user,
            customer_name=name,
            mobile=mobile,
            address=address,
            total_amount=total,
            status='Pending',
            payment_status='Unpaid'
        )

        for product in products:
            OrderItem.objects.create(
                order=order,
                product=product,
                quantity=cart[str(product.id)],
                price=product.price
            )

        try:
            client = get_razorpay_client()

            # Razorpay uses paise: Rs. 100 = 10000 paise
            amount_paise = total * 100

            razorpay_order = client.order.create({
                'amount': amount_paise,
                'currency': 'INR',
                'receipt': f'alpha_{order.id}'
            })

            order.razorpay_order_id = razorpay_order['id']
            order.save(update_fields=['razorpay_order_id'])

            return render(request, 'products/checkout.html', {
                'products': products,
                'total': total,
                'payment_ready': True,
                'order_id': order.id,
                'razorpay_order_id': razorpay_order['id'],
                'amount_paise': amount_paise,
                'razorpay_key_id': settings.RAZORPAY_KEY_ID
            })

        except Exception:
            return render(request, 'products/checkout.html', {
                'products': products,
                'total': total,
                'error': 'Payment setup failed. Please try again.'
            })

    return render(request, 'products/checkout.html', {
        'products': products,
        'total': total
    })


# Verify Razorpay Payment
@login_required(login_url='customer_login')
@require_POST
def verify_razorpay_payment(request):
    try:
        data = json.loads(request.body)

        order_id = data.get('order_id')
        payment_id = data.get('razorpay_payment_id')
        razorpay_order_id = data.get('razorpay_order_id')
        signature = data.get('razorpay_signature')

        if not all([order_id, payment_id, razorpay_order_id, signature]):
            return JsonResponse({
                'success': False,
                'message': 'Missing payment details.'
            }, status=400)

        order = get_object_or_404(
            Order,
            id=order_id,
            user=request.user,
            razorpay_order_id=razorpay_order_id
        )

        if order.payment_status == 'Paid':
            return JsonResponse({
                'success': True,
                'message': 'Payment already verified.',
                'redirect_url': reverse('my_orders')
            })

        client = get_razorpay_client()

        # Verify Razorpay signature on the server
        client.utility.verify_payment_signature({
            'razorpay_order_id': razorpay_order_id,
            'razorpay_payment_id': payment_id,
            'razorpay_signature': signature
        })

        # Fetch payment details directly from Razorpay
        payment = client.payment.fetch(payment_id)

        expected_amount = order.total_amount * 100

        if (
            payment.get('order_id') != razorpay_order_id
            or payment.get('amount') != expected_amount
            or payment.get('currency') != 'INR'
        ):
            return JsonResponse({
                'success': False,
                'message': 'Payment details do not match the order.'
            }, status=400)

        # Capture an authorized payment
        if payment.get('status') == 'authorized':
            client.payment.capture(payment_id, expected_amount)
            payment = client.payment.fetch(payment_id)

        if payment.get('status') != 'captured':
            return JsonResponse({
                'success': False,
                'message': 'Payment is not captured yet.'
            }, status=400)

        order.payment_status = 'Paid'
        order.razorpay_payment_id = payment_id
        order.status = 'Confirmed'
        order.save(update_fields=[
            'payment_status',
            'razorpay_payment_id',
            'status'
        ])

        # Clear cart only after verified payment
        request.session['cart'] = {}

        return JsonResponse({
            'success': True,
            'message': 'Payment verified successfully.',
            'redirect_url': reverse('my_orders')
        })

    except razorpay.errors.SignatureVerificationError:
        return JsonResponse({
            'success': False,
            'message': 'Payment signature verification failed.'
        }, status=400)

    except Order.DoesNotExist:
        return JsonResponse({
            'success': False,
            'message': 'Order not found.'
        }, status=404)

    except Exception:
        return JsonResponse({
            'success': False,
            'message': 'Payment verification could not be completed. Please contact support before trying again.'
        }, status=400)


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
