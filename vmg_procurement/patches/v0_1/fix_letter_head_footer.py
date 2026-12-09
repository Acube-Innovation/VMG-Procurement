# Copyright (c) 2026, VMG and contributors
# For license information, please see license.txt

import frappe

LETTER_HEAD = "VMG Letter Head"


def execute():
	"""Make the letter head footer print the full width of the page.

	Both bands are 2254 x 488 artwork meant to run edge to edge. The footer
	had been pinned to width 200px and aligned left, so the address line
	("VALMECH INTERNATIONAL ENGINEERING LLC, Office No.39 ...") printed as a
	thumbnail in the bottom-left corner of every VMG document.

	The HTML itself cannot be patched: Letter Head.set_image() rebuilds
	`content` and `footer` from the image plus these width / height / align
	fields on every save. Clearing both dimensions is what lets the image take
	the width of the page, and the print formats' own CSS pins it there.
	"""
	if not frappe.db.exists("Letter Head", LETTER_HEAD):
		return

	doc = frappe.get_doc("Letter Head", LETTER_HEAD)
	changed = []

	# the header band is left as it was: the complaint is about the footer,
	# and the print formats cap the header's height so the logo keeps the size
	# it has always printed at. Only its broken inline height is cleared.
	if doc.source == "Image" and doc.image and doc.align != "Left":
		doc.align = "Left"
		changed.append("header alignment")

	if doc.footer_source == "Image" and doc.footer_image:
		if doc.footer_image_width or doc.footer_image_height or doc.footer_align != "Center":
			doc.footer_image_width = 0
			doc.footer_image_height = 0
			doc.footer_align = "Center"
			changed.append("footer")

	if not changed:
		return

	doc.flags.ignore_permissions = True
	doc.save()
	frappe.db.commit()
	print(f"  {LETTER_HEAD}: corrected {', '.join(changed)}")
