# email_service.py
import html
import requests
import os
from dotenv import load_dotenv

load_dotenv()

def send_activation_email_brevo(to_email: str, activation_link: str, first_name: str = "") -> bool:
    """
    Envoie un email d'activation via l'API REST de Brevo.
    Cette méthode ne dépend pas du SDK 'brevo-python' et évite les erreurs de compatibilité.
    """
    api_key = os.getenv("BREVO_API_KEY")
    if not api_key:
        print("❌ Clé API Brevo manquante dans le fichier .env")
        return False

    url = "https://api.brevo.com/v3/smtp/email"
    headers = {
        "accept": "application/json",
        "api-key": api_key,
        "content-type": "application/json"
    }

    # Construction du contenu de l'email
    html_content = f"""
    <!DOCTYPE html>
    <html>
    <body>
        <h1>Bienvenue sur InchTechs !</h1>
        <p>Bonjour {html.escape(first_name) if first_name else 'cher chercheur'},</p>
        <p>Cliquez sur le lien ci-dessous pour activer votre compte :</p>
        <a href="{activation_link}">Activer mon compte</a>
        <p>Lien : {activation_link}</p>
        <p>Ce lien expire dans 24 heures.</p>
        <hr>
        <p><small>InchTechs - Plateforme de portfolios pour chercheurs</small></p>
    </body>
    </html>
    """

    payload = {
        "sender": {"name": "InchTechs", "email": "noreply@inchtechs.xyz"},  # ✅ Changé de .com à .xyz
        "to": [{"email": to_email, "name": first_name if first_name else to_email}],
        "subject": "Activez votre compte chercheur InchTechs",
        "htmlContent": html_content
    }

    try:
        response = requests.post(url, json=payload, headers=headers, timeout=10)
        if response.status_code == 201:
            print(f"✅ Email d'activation envoyé avec succès à {to_email} via Brevo (API REST)")
            return True
        else:
            print(f"❌ Erreur Brevo (API REST): {response.status_code}")
            return False
    except Exception as e:
        print(f"❌ Erreur lors de l'envoi de l'email: {e}")
        return False

def send_password_reset_email_brevo(to_email: str, reset_link: str, first_name: str = "") -> bool:
    """Envoie le lien de réinitialisation du mot de passe via Brevo."""
    api_key = os.getenv("BREVO_API_KEY")
    if not api_key:
        print("❌ Clé API Brevo manquante dans le fichier .env")
        return False

    html_content = f"""
    <!DOCTYPE html>
    <html>
    <body>
        <h1>Réinitialisation de votre mot de passe</h1>
        <p>Bonjour {html.escape(first_name) if first_name else 'cher chercheur'},</p>
        <p>Vous avez demandé à réinitialiser votre mot de passe InchTechs.
        Cliquez sur le lien ci-dessous pour en choisir un nouveau :</p>
        <p><a href="{reset_link}">Choisir un nouveau mot de passe</a></p>
        <p>Ce lien expire dans 30 minutes et ne peut être utilisé qu'une seule fois.</p>
        <p>Si vous n'êtes pas à l'origine de cette demande, ignorez ce message : votre mot de passe ne change pas.</p>
        <hr>
        <p><small>InchTechs - Plateforme de portfolios pour chercheurs</small></p>
    </body>
    </html>
    """

    payload = {
        "sender": {"name": "InchTechs", "email": "noreply@inchtechs.xyz"},
        "to": [{"email": to_email, "name": first_name if first_name else to_email}],
        "subject": "Réinitialisation de votre mot de passe InchTechs",
        "htmlContent": html_content,
    }
    headers = {"accept": "application/json", "api-key": api_key, "content-type": "application/json"}

    try:
        response = requests.post(
            "https://api.brevo.com/v3/smtp/email", json=payload, headers=headers, timeout=10
        )
        if response.status_code == 201:
            return True
        print(f"❌ Erreur Brevo (réinitialisation): {response.status_code}")
        return False
    except Exception:
        print("❌ Erreur lors de l'envoi de l'e-mail de réinitialisation")
        return False
