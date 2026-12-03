from django.contrib import admin

from .models import (
    BaselineSnapshot,
    HealthAlert,
    HealthBaseline,
    HealthReading,
    Notification,
    NotificationPreference,
)


@admin.register(HealthReading)
class HealthReadingAdmin(admin.ModelAdmin):
    list_display = (
        "astronaut_id",
        "recorded_at",
        "heart_rate",
        "oxygen_saturation",
        "sleep_duration",
        "fatigue_level",
        "source",
    )
    list_filter = ("astronaut_id", "source")
    date_hierarchy = "recorded_at"


@admin.register(BaselineSnapshot)
class BaselineSnapshotAdmin(admin.ModelAdmin):
    list_display = (
        "astronaut_id",
        "version",
        "baseline_kind",
        "window_days",
        "reading_count",
        "metric_count",
        "calculation_date",
    )
    list_filter = ("baseline_kind", "astronaut_id")
    search_fields = ("astronaut_id",)


@admin.register(HealthBaseline)
class HealthBaselineAdmin(admin.ModelAdmin):
    list_display = (
        "astronaut_id",
        "metric",
        "baseline_value",
        "std_dev",
        "sample_count",
        "baseline_status",
        "baseline_version",
        "is_current",
        "calculation_date",
    )
    list_filter = (
        "metric",
        "baseline_status",
        "is_current",
        "astronaut_id",
    )
    search_fields = ("astronaut_id",)


@admin.register(HealthAlert)
class HealthAlertAdmin(admin.ModelAdmin):
    list_display = (
        "astronaut_id",
        "metric_label",
        "source",
        "severity",
        "status",
        "recorded_at",
        "acknowledged_by",
        "resolved_by",
    )
    list_filter = ("source", "severity", "status", "astronaut_id")
    search_fields = ("astronaut_id", "metric", "observation")
    date_hierarchy = "recorded_at"


@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):
    list_display = (
        "astronaut_id",
        "channel",
        "category",
        "title",
        "severity",
        "delivery_status",
        "is_read",
        "created_at",
    )
    list_filter = (
        "channel",
        "category",
        "delivery_status",
        "is_read",
        "astronaut_id",
    )
    search_fields = ("astronaut_id", "title", "body")


@admin.register(NotificationPreference)
class NotificationPreferenceAdmin(admin.ModelAdmin):
    list_display = (
        "astronaut_id",
        "health_alerts",
        "sleep_reminders",
        "weekly_summary",
        "medical_messages",
        "updated_at",
    )
    search_fields = ("astronaut_id",)
