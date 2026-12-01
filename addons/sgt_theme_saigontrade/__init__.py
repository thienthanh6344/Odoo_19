# -*- coding: utf-8 -*-
from . import controllers


def post_init_hook(env):
    """Ensure Vietnamese language is installed and activated on module install."""
    lang_vi = env['res.lang'].with_context(active_test=False).search([('code', '=', 'vi_VN')], limit=1)
    if lang_vi and not lang_vi.active:
        wiz = env['base.language.install'].create({
            'lang_ids': [(6, 0, [lang_vi.id])],
            'overwrite': True,
        })
        wiz.lang_install()
    # If website module is installed, activate vi_VN on websites
    if 'website' in env:
        websites = env['website'].search([])
        if lang_vi and websites:
            for w in websites:
                if lang_vi not in w.language_ids:
                    w.write({'language_ids': [(4, lang_vi.id)]})
