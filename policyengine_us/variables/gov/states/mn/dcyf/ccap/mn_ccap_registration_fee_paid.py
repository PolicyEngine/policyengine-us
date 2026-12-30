from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.mn.dcyf.ccap.mn_ccap_provider_type import (
    MNCCAPProviderType,
)

ENTRY = "mn_ccap_registration_fee"


def _annual_limits(person, month, p):
    county = person.household("county_str", month.this_year).astype(str)
    # Provider location is unavailable. Use the home county, allowing the
    # highest fees for missing counties (including the default, Aitkin).
    entered = np.char.endswith(county, "_COUNTY_MN") & (county != "AITKIN_COUNTY_MN")
    county = where(entered, county, "HENNEPIN_COUNTY_MN")
    # St. Cloud spans three counties and uses Sherburne's higher maximum.
    near_st_cloud = (county == "BENTON_COUNTY_MN") | (county == "STEARNS_COUNTY_MN")
    county = where(near_st_cloud, "SHERBURNE_COUNTY_MN", county)
    family = p.maximum["FAMILY_CHILD_CARE"][county]
    center = p.maximum["CHILD_CARE_CENTER"][county]
    provider = person("mn_ccap_provider_type", month)
    # A center is also the default for an unspecified provider.
    maximum = where(
        provider == MNCCAPProviderType.LICENSE_EXEMPT, center, max_(family, center)
    )
    eligible = person("mn_ccap_eligible_child", month) & (
        provider != MNCCAPProviderType.LEGAL_NON_LICENSED
    )
    return p.fees_per_child * eligible * maximum


class mn_ccap_registration_fee_paid(Variable):
    value_type = float
    entity = SPMUnit
    unit = USD
    label = "Registration fees paid by Minnesota CCAP"
    definition_period = MONTH
    defined_for = "mn_ccap_eligible"
    reference = (
        "https://www.revisor.mn.gov/statutes/cite/142E.17",
        "https://edocs.dhs.state.mn.us/lfserver/Public/DHS-6443D-ENG#page=5",
        "https://www.dhs.state.mn.us/main/groups/manuals/documents/pub/mndhs-063513.pdf#page=283",
    )

    def formula(spm_unit, period, parameters):
        simulation = spm_unit.simulation
        if not has_input_for_period(simulation, ENTRY, period):
            return spm_unit.filled_array(0)
        p = parameters(period).gov.states.mn.dcyf.ccap.registration_fee
        if not p.limit_in_effect:
            return spm_unit(ENTRY, period)

        # Annual inputs split across months, so track dollars paid in the
        # calendar year. Earlier uncapped months do not use up the limit.
        paid = 0
        highest_limits = 0
        for month in period.this_year.get_subperiods(MONTH)[: period.start.month]:
            p = parameters(month).gov.states.mn.dcyf.ccap.registration_fee
            if not p.limit_in_effect or not has_input_for_period(
                simulation, ENTRY, month
            ):
                continue
            fee = where(spm_unit("mn_ccap_eligible", month), spm_unit(ENTRY, month), 0)
            limits = _annual_limits(spm_unit.members, month, p)
            # Each child keeps the highest limit of the months with a fee, so
            # siblings can change providers in opposite directions.
            charged = spm_unit.project(fee > 0)
            highest_limits = max_(highest_limits, where(charged, limits, 0))
            unused = max_(spm_unit.sum(highest_limits) - paid, 0)
            this_month = min_(fee, min_(spm_unit.sum(limits), unused))
            paid = paid + this_month
        return this_month
