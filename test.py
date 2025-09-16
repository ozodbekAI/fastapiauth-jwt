import asyncio
from aiosmtplib import send
from email.mime.text import MIMEText

async def main():
    msg = MIMEText("Test email from FastAPI project")
    msg["From"] = "mrrlionnn@gmail.com"
    msg["To"] = "ozodbekakramjonov7@gmail.com"
    msg["Subject"] = "Test Email"

    try:
        await send(
            msg,
            hostname="smtp.gmail.com",
            port=587,
            start_tls=True,
            username="mrrlionnn@gmail.com",
            password="fjsg dhds krox ligf",  # app password
        )
        print("Email sent ✅")
    except Exception as e:
        print("Error:", e)

asyncio.run(main())
