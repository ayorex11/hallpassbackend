from django.contrib import admin

from hostels.models import Bed, Floor, Hostel, Room


class FloorInline(admin.TabularInline):
    model = Floor
    extra = 0


@admin.register(Hostel)
class HostelAdmin(admin.ModelAdmin):
    list_display = ('name', 'gender', 'price_per_bed', 'is_active')
    list_filter = ('gender', 'is_active')
    search_fields = ('name',)
    inlines = [FloorInline]


class RoomInline(admin.TabularInline):
    model = Room
    extra = 0


@admin.register(Floor)
class FloorAdmin(admin.ModelAdmin):
    list_display = ('hostel', 'floor_number', 'label')
    list_filter = ('hostel',)
    inlines = [RoomInline]


class BedInline(admin.TabularInline):
    model = Bed
    extra = 0


@admin.register(Room)
class RoomAdmin(admin.ModelAdmin):
    list_display = ('room_number', 'floor', 'total_beds', 'status')
    list_filter = ('status', 'floor__hostel')
    inlines = [BedInline]
    fields = ('floor', 'room_number', 'image', 'total_beds', 'status')


@admin.register(Bed)
class BedAdmin(admin.ModelAdmin):
    list_display = ('bed_label', 'room', 'status', 'occupant')
    list_filter = ('status',)
