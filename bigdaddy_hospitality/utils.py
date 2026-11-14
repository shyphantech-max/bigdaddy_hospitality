import pyqrcode


def qr_data_uri(text: str, scale: int = 5) -> str:
	"""PNG data URI for print formats: {{ qr_data_uri(doc.pass_code) }}"""
	code = pyqrcode.create(str(text or ""), error="M")
	return "data:image/png;base64," + code.png_as_base64_str(scale=scale, quiet_zone=2)
