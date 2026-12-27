from policyengine_us.model_api import *


class oh_other_subtractions(Variable):
    value_type = float
    entity = Person
    label = "Ohio other deductions"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.OH
    documentation = (
        "Ohio Schedule of Adjustments deductions (lines 13-46; lines 13-45 in 2024) "
        "not otherwise modeled, entered as a positive amount. Do not include "
        "Social Security, military retirement, 529 deductions, educator "
        "expenses, disability benefits, medical expenses, U.S. government interest, "
        "state tax refunds, business income deductions, capital gain deductions, or "
        "repayments of income reported in a prior year (line 29 in 2025; see "
        "oh_claim_of_right_deduction), which PolicyEngine computes separately. "
        "Do include the part of a Pell Grant or Ohio College Opportunity Grant "
        "that paid for room and board and is in federal adjusted gross income "
        "(line 38 in 2025), which PolicyEngine does not compute."
    )
    reference = "https://dam.assets.ohio.gov/image/upload/v1767095693/tax.ohio.gov/forms/ohio_individual/individual/2025/it1040-booklet.pdf#page=20"
