from policyengine_us.model_api import *


class ct_tfa_self_support_exempt_vehicle_equity(Variable):
    value_type = float
    entity = SPMUnit
    label = "Connecticut TFA vehicle equity exempt for self-support"
    documentation = (
        "Report the positive equity included in total vehicle equity that is "
        "separately exempt under UPM § 8550.15(A)(14), such as a vehicle "
        "required by the terrain for necessary business transportation. "
        "Omit these vehicles from both highest-equity inputs."
    )
    definition_period = MONTH
    quantity_type = STOCK
    unit = USD
    reference = "https://portal.ct.gov/dss/-/media/departments-and-agencies/dss/upms/upm8---special-programs-saga-jobs-first-program/8550_15.doc?rev=cfa5e404b9254f7e8d87c07c46563c6f"
