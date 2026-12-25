from policyengine_us.model_api import *


def _is_entered(simulation, name, year):
    """Whether the caller entered ``name`` for a period in ``year``.

    Core records each input by variable, branch and period. A value that a
    formula calculated isn't recorded.
    """
    keys = getattr(simulation, "_user_input_keys", None) or ()
    branches = set(simulation._get_visible_branch_names())
    return any(
        variable == name and branch in branches and entered.start.year == year
        for variable, branch, entered in keys
    )


def receives_calworks_aid(spm_unit, period, payment):
    """Whether the family receives CalWORKs aid in the year.

    ``payment`` is the amount a rule goes by: ``tanf``, after take-up, or
    ``ca_tanf``, before it. If the caller entered that amount, or the
    ``ca_tanf`` behind it, a positive amount means the family receives aid and
    zero means it doesn't. Otherwise ``ca_calworks_receives_aid`` decides, so a
    withheld grant still counts as aid.

    Core keeps one array for all households, so once one household enters an
    amount, the others' reads as zero (PolicyEngine/policyengine-core#810).
    """
    year = period.this_year
    simulation = spm_unit.simulation
    if any(
        _is_entered(simulation, name, year.start.year) for name in {payment, "ca_tanf"}
    ):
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
