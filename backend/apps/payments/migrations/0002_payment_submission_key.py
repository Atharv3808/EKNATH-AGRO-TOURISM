from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("payments", "0001_initial")]
    operations = [
        migrations.AddField(
            model_name="payment", name="submission_key", field=models.UUIDField(null=True, editable=False),
        ),
        migrations.AddConstraint(
            model_name="payment",
            constraint=models.UniqueConstraint(fields=["submission_key"], name="uniq_payment_submission_key"),
        ),
    ]
