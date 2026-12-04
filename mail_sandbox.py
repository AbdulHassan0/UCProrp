"""Synthetic mail round-trip through an explicitly local SMTP capture server.
No Gmail credentials, real addresses, remote SMTP, or production delivery.
"""
import smtplib
import re
import hashlib
from email import policy
from email.parser import BytesParser
from email.message import EmailMessage

SENDER="sender@recoverydesk.example"
RECIPIENT="review@recoverydesk.example"

def test_message(store,lead_id):
    if not re.fullmatch(r"DEMO-[0-9]{3,8}",lead_id):
        raise ValueError("Synthetic lead ID required")
    original=BytesParser(policy=policy.default).parsebytes(store.review_message(lead_id))
    message=EmailMessage(policy=policy.SMTP)
    message["From"]=SENDER
    message["To"]=RECIPIENT
    message["Subject"]="[SANDBOX ONLY] "+str(original["Subject"])
    message["Message-ID"]="<"+lead_id.lower()+".review@recoverydesk.example>"
    message["X-RecoveryDesk-Mode"]="simulation-only"
    message.set_content(original.get_content())
    return message

def capture(store,lead_id,port=1025,confirmed=False,smtp_factory=smtplib.SMTP):
    if confirmed is not True or type(port) is not int or not 1024<=port<=65535:
        raise ValueError("Explicit local capture confirmation and nonprivileged port required")
    message=test_message(store,lead_id)
    with smtp_factory("127.0.0.1",port,timeout=5) as smtp:
        refused=smtp.send_message(message,from_addr=SENDER,to_addrs=[RECIPIENT])
        if refused:raise RuntimeError("Local SMTP capture refused message")
    return {"captured":True,"external_delivery":False,"message_id":str(message["Message-ID"])}

def parse_test_reply(raw,lead_id):
    if not isinstance(raw,bytes) or not 0<len(raw)<=65536:
        raise ValueError("Expected small synthetic RFC822 message")
    if not re.fullmatch(r"DEMO-[0-9]{3,8}",lead_id):raise ValueError("Synthetic lead required")
    message=BytesParser(policy=policy.default).parsebytes(raw)
    if message.defects or message.is_multipart():raise ValueError("Plain single-part test reply required")
    for header in ("From","To","Message-ID","In-Reply-To","X-RecoveryDesk-Mode"):
        if len(message.get_all(header,[]))!=1:raise ValueError("Unique correlation headers required")
    if message.get_content_type()!="text/plain":raise ValueError("Plain text required")
    if str(message["X-RecoveryDesk-Mode"])!="simulation-only":raise ValueError("Synthetic reply marker missing")
    expected="<"+lead_id.lower()+".review@recoverydesk.example>"
    if str(message["In-Reply-To"])!=expected:raise ValueError("Reply does not match lead")
    if [a.addr_spec for a in message["From"].addresses]!=[RECIPIENT] or [a.addr_spec for a in message["To"].addresses]!=[SENDER]:
        raise ValueError("Reserved test addresses required")
    mid=str(message["Message-ID"])
    if not re.fullmatch(r"<[a-zA-Z0-9.-]+@recoverydesk\.example>",mid):raise ValueError("Synthetic Message-ID required")
    body=message.get_content().strip().lower()
    if body not in {"interested","declined","opt-out"}:raise ValueError("Ambiguous reply; manual review required")
    return {"lead_id":lead_id,"message_id":mid,"classification":body,"digest":hashlib.sha256(raw).hexdigest(),"synthetic":True}

def test_reply(lead_id,response):
    if response not in {"interested","declined","opt-out"} or not re.fullmatch(r"DEMO-[0-9]{3,8}",lead_id):
        raise ValueError("Invalid synthetic response")
    msg=EmailMessage(policy=policy.SMTP)
    msg["From"]=RECIPIENT;msg["To"]=SENDER
    msg["Subject"]="Re: synthetic test"
    msg["Message-ID"]="<"+lead_id.lower()+"."+response+"@recoverydesk.example>"
    msg["In-Reply-To"]="<"+lead_id.lower()+".review@recoverydesk.example>"
    msg["X-RecoveryDesk-Mode"]="simulation-only"
    msg.set_content(response)
    return msg.as_bytes()
