import aiosmtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from jinja2 import Template
from app.core.config import settings
import logging


logger = logging.getLogger(__name__)


class EmailService:
    def __init__(self):
        self.smtp_server = settings.SMTP_SERVER
        self.smtp_port = settings.SMTP_PORT
        self.smtp_username = settings.SMTP_USERNAME
        self.smtp_password = settings.SMTP_PASSWORD
        self.from_email = settings.FROM_EMAIL

    async def send_email(self, to_email: str, subject: str, html_content: str, text_content: str = None):
        try:
            msg = MIMEMultipart('alternative')
            msg['Subject'] = subject
            msg['From'] = self.from_email
            msg['To'] = to_email

            if text_content:
                part1 = MIMEText(text_content, 'plain')
                msg.attach(part1)

            part2 = MIMEText(html_content, 'html')
            msg.attach(part2)

            await aiosmtplib.send(
                msg,
                hostname=self.smtp_server,
                port=self.smtp_port,
                start_tls=True,
                username=self.smtp_username,
                password=self.smtp_password,
            )
            logger.info(f"Email sent successfully to {to_email}")
            print("Email sent successfully to:", to_email)
            return True
        except Exception as e:
            logger.error(f"Failed to send email to {to_email}: {str(e)}")
            return False

    async def send_confirmation_email(self, email: str, code: str):
        template = Template("""
        <h2>Email Tasdiqlash</h2>
        <p>Assalomu alaykum!</p>
        <p>Akkauntingizni tasdiqlash uchun quyidagi kodni kiriting:</p>
        <h3 style="color: #007bff; font-size: 24px;">{{ code }}</h3>
        <p>Bu kod 10 daqiqa davomida amal qiladi.</p>
        <p>Agar siz bu so'rovni yubormagansiz, ushbu xabarni e'tiborsiz qoldiring.</p>
        """)
        
        html_content = template.render(code=code)
        print("HTML Content:", html_content)  # For debugging
        await self.send_email(email, "Email Tasdiqlash", html_content)

    async def send_password_reset_email(self, email: str, reset_link: str):
        template = Template("""
        <h2>Parolni Tiklash</h2>
        <p>Assalomu alaykum!</p>
        <p>Parolingizni tiklash uchun quyidagi havolani bosing:</p>
        <a href="{{ reset_link }}" style="background-color: #007bff; color: white; padding: 10px 20px; text-decoration: none; border-radius: 5px;">Parolni Tiklash</a>
        <p>Bu havola 1 soat davomida amal qiladi.</p>
        <p>Agar siz parolni tiklash so'rovini yubormagansiz, ushbu xabarni e'tiborsiz qoldiring.</p>
        """)
        
        html_content = template.render(reset_link=reset_link)
        await self.send_email(email, "Parolni Tiklash", html_content)