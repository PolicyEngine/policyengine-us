from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.tanf.cash._payment_decides import (
    _payment_decides,
)


def receives_calworks_aid(spm_unit, period, payment, parameters):
    """Whether the family receives CalWORKs aid in the year.

    ``payment`` is the amount a rule goes by: ``tanf``, after take-up, or
    ``ca_tanf``, before it. If the caller entered that amount, or one that
    feeds it, a positive amount means the family receives aid and zero means it
    doesn't. The amount also decides when a reform ends it. Otherwise
    ``ca_calworks_receives_aid`` decides, so a withheld grant still counts.

    Core keeps one array for all households, so once one household enters an
    amount, the others' reads as zero (PolicyEngine/policyengine-core#810).
    """
    year = period.this_year
    names = {payment, "ca_tanf"}
    if payment == "tanf":
        names.add("tanf_if_takes_up")
    if _payment_decides(spm_unit, year, names, parameters):
        return spm_unit(payment, year) > 0
    receives_aid = spm_unit("ca_calworks_receives_aid", year)
    if payment == "tanf":
        return receives_aid & spm_unit("takes_up_tanf_if_eligible", year)
    return receives_aid


class ca_calworks_receives_aid(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Considered to receive CalWORKs aid"
    definition_period = YEAR
    defined_for = "ca_tanf_eligible"
    # MPP 44-315.5 and 44-315.8
    reference = "https://www.cdss.ca.gov/Portals/9/Regs/Man/EAS/12EAS.docx?ver=2024-10-31-081646-803"

    def formula(spm_unit, period, parameters):
        # Withholding a positive grant does not end recipient status. The grant
        # is never negative, so the year's sum is positive if any month's is.
        return add(spm_unit, period, ["ca_tanf_grant_before_minimum"]) > 0
