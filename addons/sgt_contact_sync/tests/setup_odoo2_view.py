# -*- coding: utf-8 -*-
"""Setup partner custom fields view in Odoo 2 with all 20 target fields."""

import xmlrpc.client

def setup_view():
    url2 = "http://127.0.0.1:8071"
    db2 = "odoo_02"
    login = "tranthien442005@gmail.com"
    pwd = "123456"

    c2 = xmlrpc.client.ServerProxy(f"{url2}/xmlrpc/2/common")
    o2 = xmlrpc.client.ServerProxy(f"{url2}/xmlrpc/2/object")
    u2 = c2.authenticate(db2, login, pwd, {})

    view_arch = """<data>
    <xpath expr="//notebook" position="inside">
        <page string="Thông tin SGT (Custom Fields)" name="sgt_custom_fields">
            <group string="Thông tin cá nhân &amp; Liên hệ">
                <group>
                    <field name="x_custome_fields_firstname" string="First Name"/>
                    <field name="x_custome_fields_lastname" string="Last Name"/>
                    <field name="x_custome_fields_salutation" string="Salutation"/>
                    <field name="x_custome_fields_jobtitle" string="Job Title"/>
                    <field name="x_custome_fields_sgt_country" string="Country (SGT)"/>
                    <field name="x_website" string="Website"/>
                    <field name="x_custome_fields_type_contact" string="Type Contact"/>
                    <field name="x_id" string="Getfly ID / Custom ID"/>
                </group>
                <group>
                    <field name="x_expo" string="Expo / BD"/>
                    <field name="x_custome_fields_event" string="Event"/>
                    <field name="x_custome_fields_event_location" string="Event Location"/>
                    <field name="x_custome_fields_email_report" string="Email Report"/>
                    <field name="x_custome_fields_fb_industry" string="FB Industry"/>
                    <field name="x_custome_fields_product_category" string="Product Category"/>
                    <field name="x_custome_fields_url_zalo_group" string="URL Zalo Group"/>
                    <field name="x_custome_fields_url_whatsapp_group" string="URL WhatsApp Group"/>
                    <field name="x_custome_fields_url_fb_profile" string="URL FB Profile"/>
                </group>
            </group>
            <group string="Chi tiết sản phẩm &amp; Ghi chú">
                <field name="x_custome_fields_product_details" string="Product Details"/>
                <field name="x_custome_fields_notes" string="SGT Notes"/>
            </group>
        </page>
    </xpath>
</data>"""

    existing = o2.execute_kw(
        db2, u2, pwd, "ir.ui.view", "search", [[("name", "=", "res.partner.form.sgt.custom")]]
    )
    if existing:
        o2.execute_kw(
            db2, u2, pwd, "ir.ui.view", "write", [existing, {"arch": view_arch}]
        )
        print("Updated view in Odoo 2 with all 20 fields:", existing)
    else:
        vid = o2.execute_kw(
            db2,
            u2,
            pwd,
            "ir.ui.view",
            "create",
            [
                {
                    "name": "res.partner.form.sgt.custom",
                    "model": "res.partner",
                    "inherit_id": 127,
                    "arch": view_arch,
                    "type": "form",
                }
            ],
        )
        print("Created view in Odoo 2 ID with all 20 fields:", vid)


if __name__ == "__main__":
    setup_view()
