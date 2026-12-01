"""Tests du document unique d'évaluation des risques professionnels
(R4121-1 à R4121-4) : une page par poste actif — l'unité de travail
de Dudu — avec dangers, points d'attention, décisions collégiales
datées et actions de prévention. Les postes archivés restent hors
inventaire ; le document est réservé à l'équipe connectée."""
from django.test import TestCase
from django.urls import reverse

from .models import Poste, Utilisateur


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

    def test_actions_et_decisions_listees(self):
        reponse = self.client.get(reverse("document_unique"))
        self.assertContains(reponse, "Actions de prévention")
        self.assertContains(reponse, "Décisions collégiales")

    def test_anonyme_redirige(self):
        """Le document est tenu à disposition de l'équipe (R4121-4),
        pas de la navigation publique."""
        self.client.logout()
        reponse = self.client.get(reverse("document_unique"))
        self.assertEqual(reponse.status_code, 302)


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
