
from django.contrib import admin
from django.urls import path
from django.template.response import TemplateResponse
from django.db.models import Sum
from django.db.models.functions import TruncMonth
from django.utils import timezone

from .models import Product, Order, OrderItem


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = ('id', 'name', 'category', 'price', 'stock')
    search_fields = ('name', 'category')
    list_filter = ('category',)


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = (
        'id',
        'customer_name',
        'mobile',
        'total_amount',
        'status',
        'payment_status',
        'created_at'
    )

    search_fields = (
        'customer_name',
        'mobile',
        'razorpay_order_id',
        'razorpay_payment_id'
    )

    list_filter = (
        'status',
        'payment_status',
        'created_at'
    )

    readonly_fields = (
        'razorpay_order_id',
        'razorpay_payment_id'
    )


@admin.register(OrderItem)
class OrderItemAdmin(admin.ModelAdmin):
    list_display = ('id', 'order', 'product', 'quantity', 'price')


def custom_dashboard(request):
    total_products = Product.objects.count()
    total_orders = Order.objects.count()

    pending_orders = Order.objects.filter(status='Pending').count()
    delivered_orders = Order.objects.filter(status='Delivered').count()

    total_sales = (
        Order.objects.filter(
            status='Delivered',
            payment_status='Paid'
        )
        .aggregate(total=Sum('total_amount'))['total'] or 0
    )

    monthly_data = (
        Order.objects.filter(
            status='Delivered',
            payment_status='Paid'
        )
        .annotate(month=TruncMonth('created_at'))
        .values('month')
        .annotate(total=Sum('total_amount'))
        .order_by('month')
    )

    sales_lookup = {
        row['month'].strftime('%Y-%m'): row['total']
        for row in monthly_data
    }

    today = timezone.localdate()
    chart_data = []

    for i in range(5, -1, -1):
        month_number = today.month - i
        year = today.year

        while month_number <= 0:
            month_number += 12
            year -= 1

        key = f"{year}-{month_number:02d}"

        chart_data.append({
            'label': timezone.datetime(
                year, month_number, 1
            ).strftime('%b %Y'),
            'amount': sales_lookup.get(key, 0),
        })

    max_sales = max(
        (item['amount'] for item in chart_data),
        default=0
    )

    for item in chart_data:
        item['width'] = (
            item['amount'] / max_sales * 100
            if max_sales else 0
        )

    recent_orders = Order.objects.order_by('-created_at')[:10]

    context = {
        **admin.site.each_context(request),
        'title': 'ALPHA CLOTHING Dashboard',
        'total_products': total_products,
        'total_orders': total_orders,
        'pending_orders': pending_orders,
        'delivered_orders': delivered_orders,
        'total_sales': total_sales,
        'recent_orders': recent_orders,
        'chart_data': chart_data,
    }

    return TemplateResponse(
        request,
        'admin/custom_dashboard.html',
        context
    )


original_get_urls = admin.site.get_urls


def custom_get_urls():
    custom_urls = [
        path(
            'dashboard/',
            admin.site.admin_view(custom_dashboard),
            name='custom_dashboard'
        ),
    ]

    return custom_urls + original_get_urls()


admin.site.get_urls = custom_get_urls
