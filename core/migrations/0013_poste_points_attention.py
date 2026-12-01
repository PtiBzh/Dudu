"""Un point d'attention texte par poste : matière première du
document unique (une page par poste)."""
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("core", "0012_reglages_zoom_decimal")]

    operations = [
        migrations.AddField(
            model_name="poste",
            name="points_attention",
            field=models.TextField(blank=True, verbose_name="points d'attention"),
        ),
    ]
