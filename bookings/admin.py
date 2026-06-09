from django.contrib import admin

from bookings.models import Booking, HoldMembership, HoldSession, Payment


class HoldMembershipInline(admin.TabularInline):
    model = HoldMembership
    extra = 0


@admin.register(HoldSession)
class HoldSessionAdmin(admin.ModelAdmin):
    list_display = ('hold_code', 'room', 'organizer', 'max_occupants', 'status', 'expires_at')
    list_filter = ('status',)
    search_fields = ('hold_code', 'organizer__email')
    inlines = [HoldMembershipInline]


@admin.register(HoldMembership)
class HoldMembershipAdmin(admin.ModelAdmin):
    list_display = ('student', 'hold_session', 'bed', 'has_paid', 'joined_at')
    list_filter = ('has_paid',)


@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    list_display = ('paystack_reference', 'amount', 'status', 'initiated_at', 'confirmed_at')
    list_filter = ('status',)
    search_fields = ('paystack_reference',)


@admin.register(Booking)
class BookingAdmin(admin.ModelAdmin):
    list_display = ('booking_reference', 'student', 'hostel', 'room', 'bed', 'is_verified', 'created_at')
    list_filter = ('is_verified', 'hostel')
    search_fields = ('booking_reference', 'student__email')
