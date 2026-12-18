from django.db import migrations


def mark_groups(apps, schema_editor):
    config = apps.get_model("gst", "GSTConfiguration")
    config.objects.filter(
        code__in=["COTTAGE_UPTO_7500", "COTTAGE_ABOVE_7500", "TENT_ACCOM"], rate_group=""
    ).update(rate_group="ACCOMMODATION")
    config.objects.filter(code="HALL_CATERING_PKG").update(requires_supply_confirmation=True)


class Migration(migrations.Migration):
    dependencies = [("gst", "0003_gstconfiguration_rate_group_and_more")]
    operations = [migrations.RunPython(mark_groups, migrations.RunPython.noop)]
