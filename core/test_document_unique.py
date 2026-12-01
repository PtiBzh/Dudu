"""Tests du document unique d'évaluation des risques professionnels
(R4121-1 à R4121-4) : une page par poste actif — l'unité de travail
de Dudu — avec dangers, points d'attention, décisions collégiales
datées et actions de prévention. Les postes archivés restent hors
inventaire ; le document est réservé à l'équipe connectée."""
import tempfile
from pathlib import Path

from django.test import TestCase, override_settings
from django.urls import reverse

from .models import Poste, Utilisateur

# Dossier isolé pour la photo du test PDF : rien ne doit arriver
# dans le dossier du projet (la CI commite tout).
MEDIAS_TESTS = Path(tempfile.mkdtemp(prefix="dudu-document-tests-"))


class DocumentUniqueFixture(TestCase):
    """Alice connectée, un poste actif documenté, un poste archivé."""

    def setUp(self):
        self.alice = Utilisateur.objects.create_user(
            "alice", password="mot de passe-123"
        )
        self.client.login(username="alice", password="mot de passe-123")
        self.actif = Poste.objects.create(
            nom="Manutention remorque planches",
            description="La remorque est trop haute, on se cogne la tête.",
            auteur=self.alice,
            points_attention="Prévoir deux personnes pour la manutention.",
        )
        self.archive = Poste.objects.create(
            nom="Vieux ponton pourri", auteur=self.alice, archive=True
        )


class DocumentUniqueTests(DocumentUniqueFixture):
    def test_chaque_poste_actif_a_sa_page(self):
        reponse = self.client.get(reverse("document_unique"))
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, self.actif.nom)
        self.assertContains(reponse, "Prévoir deux personnes")
        # Une section .page par poste actif, plus la couverture
        # (class="page couverture") : 1 occurrence stricte.
        self.assertContains(reponse, 'class="page"', count=1)

    def test_poste_archive_hors_inventaire(self):
        reponse = self.client.get(reverse("document_unique"))
        self.assertNotContains(reponse, self.archive.nom)

    def test_mentions_legales_presentes(self):
        """R4121-1 et suivants : la couverture cite les textes, la
        conservation de 40 ans et la mise à jour annuelle."""
        reponse = self.client.get(reverse("document_unique"))
        self.assertContains(reponse, "R4121-1")
        self.assertContains(reponse, "40 ans")
        self.assertContains(reponse, "Mise à jour", count=1)

    def test_dangers_et_cotation_affiches(self):
        reponse = self.client.get(reverse("document_unique"))
        self.assertContains(reponse, "Situation et dangers constatés")
        self.assertContains(reponse, "on se cogne la tête")
        self.assertContains(reponse, "Gravité potentielle")
        self.assertContains(reponse, "Fréquence d'exposition")

    def test_sommaire_cliquable(self):
        """Page 2 : le sommaire mène à chaque poste — chaque ligne
        pointe l'ancre de sa page, le PDF rendra les vrais numéros."""
        reponse = self.client.get(reverse("document_unique"))
        self.assertContains(reponse, "Sommaire")
        self.assertContains(reponse, f'href="#poste-{self.actif.pk}"')
        self.assertContains(reponse, f'id="poste-{self.actif.pk}"')

    def test_juste_les_risques_et_bonnes_pratiques(self):
        """Le document porte les risques et les bonnes pratiques ;
        le programme d'actions vit dans l'application, pas là."""
        reponse = self.client.get(reverse("document_unique"))
        self.assertNotContains(reponse, "Actions de prévention")
        self.assertNotContains(reponse, "L4121-3-1")
        self.assertContains(reponse, "Décisions collégiales")

    def test_anonyme_redirige(self):
        """Le document est tenu à disposition de l'équipe (R4121-4),
        pas de la navigation publique."""
        self.client.logout()
        reponse = self.client.get(reverse("document_unique"))
        self.assertEqual(reponse.status_code, 302)


class DocumentUniquePdfTests(DocumentUniqueFixture):
    """Le document unique se télécharge aussi en PDF (WeasyPrint) :
    une page A4 par poste, photos comprises, prêt à archiver."""

    def test_pdf_genere(self):
        reponse = self.client.get(reverse("document_unique_pdf"))
        self.assertEqual(reponse.status_code, 200)
        self.assertEqual(reponse["Content-Type"], "application/pdf")
        self.assertTrue(reponse.content.startswith(b"%PDF"))
        self.assertIn("document-unique-", reponse["Content-Disposition"])

    @override_settings(MEDIA_ROOT=MEDIAS_TESTS)
    def test_pdf_avec_photo(self):
        """Une photo « avant » embarquée : WeasyPrint la lit depuis
        le disque (MEDIA_ROOT), pas depuis l'URL de l'app."""
        import io

        from django.core.files.base import ContentFile
        from PIL import Image

        from .models import Photo

        tampon = io.BytesIO()
        Image.new("RGB", (120, 80), (30, 90, 30)).save(
            tampon, format="JPEG"
        )
        photo = Photo(
            auteur=self.alice,
            poste=self.actif,
            type=Photo.Type.AVANT,
        )
        photo.fichier.save(
            "photo-unique-test.jpg",
            ContentFile(tampon.getvalue()),
            save=True,
        )
        reponse = self.client.get(reverse("document_unique_pdf"))
        self.assertEqual(reponse.status_code, 200)
        self.assertTrue(reponse.content.startswith(b"%PDF"))
        photo.fichier.delete(save=False)

    def test_pdf_anonyme_redirige(self):
        self.client.logout()
        reponse = self.client.get(reverse("document_unique_pdf"))
        self.assertEqual(reponse.status_code, 302)
        self.assertFalse(reponse.get("Content-Disposition"))


class PointsAttentionTests(DocumentUniqueFixture):
    def donnees_poste(self, **modifs):
        donnees = {
            "nom": self.actif.nom,
            "description": self.actif.description,
            "lieu": "",
            "gravite": "",
            "frequence": "",
            "origine": Poste.Origine.CONSTAT,
            "points_attention": "Deux personnes minimum.",
            "latitude": "",
            "longitude": "",
        }
        donnees.update(modifs)
        return donnees

    def test_point_d_attention_edite_par_le_formulaire(self):
        """L'auteur saisit les points d'attention depuis la fiche."""
        reponse = self.client.post(
            reverse("poste_modifier", args=[self.actif.pk]),
            self.donnees_poste(),
        )
        self.assertRedirects(
            reponse, reverse("poste_detail", args=[self.actif.pk])
        )
        self.actif.refresh_from_db()
        self.assertEqual(
            self.actif.points_attention, "Deux personnes minimum."
        )

    def test_point_d_attention_vide_autorise(self):
        reponse = self.client.post(
            reverse("poste_modifier", args=[self.actif.pk]),
            self.donnees_poste(points_attention=""),
        )
        self.assertEqual(reponse.status_code, 302)
        self.actif.refresh_from_db()
        self.assertEqual(self.actif.points_attention, "")

    def test_point_d_attention_sur_la_fiche(self):
        reponse = self.client.get(
            reverse("poste_detail", args=[self.actif.pk])
        )
        self.assertContains(reponse, "Points d'attention")
        self.assertContains(reponse, "Prévoir deux personnes")
