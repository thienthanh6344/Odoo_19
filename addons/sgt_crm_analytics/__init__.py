# -*- coding: utf-8 -*-
from . import models
from . import controllers


def post_init_hook(env):
    """Run automatically when module is installed to populate realistic demo CRM analytics data."""
    env["crm.analytics.dashboard"].generate_demo_data()
