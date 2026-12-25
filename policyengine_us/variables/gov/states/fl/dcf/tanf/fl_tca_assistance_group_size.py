from policyengine_us.model_api import *


class fl_tca_assistance_group_size(Variable):
    value_type = int
    entity = SPMUnit
    label = "Florida TCA assistance group size"
    definition_period = MONTH
    reference = (
        "https://www.leg.state.fl.us/statutes/index.cfm?App_mode=Display_Statute&URL=0400-0499/0414/Sections/0414.095.html",
        "https://ffic.myflfamilies.com/manual/1410.pdf#page=54",
        "https://ffic.myflfamilies.com/manual/1410.pdf#page=62",
    )
    documentation = """
    Without a minor child, only the person who qualifies because of pregnancy
    is in the group. DCF leaves the other parent out of it. With a minor child,
    the model counts everybody in the SPM unit. Income, assets and housing costs
    still come from the whole unit in both cases, because the sources that were
    read don't settle whose income is deemed to a pregnant applicant.
    """
    defined_for = StateCode.FL

    def formula(spm_unit, period, parameters):
        has_child = spm_unit.any(spm_unit.members("fl_tca_minor_child", period))
        pregnant = add(spm_unit, period, ["fl_tca_pregnancy_eligible"])
        pregnancy_only = ~has_child & (pregnant > 0)
        size = spm_unit("spm_unit_size", period.this_year)
        return where(pregnancy_only, pregnant, size)
