"""The test mail backend accepts any address, so a sender the real SMTP backend rejects would
only fail in a running stack: every sign-in code and invitation mail would crash."""

from email.headerregistry import AddressHeader

from config.env import Env


def test_the_default_sender_parses_without_defects() -> None:
    # The SMTP backend refuses an address with any parser defect (smtp.EmailBackend.prep_address).
    sender = Env.model_fields["default_from_email"].default
    assert [str(d) for d in AddressHeader.value_parser(sender).all_defects] == []
