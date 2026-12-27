from policyengine_us.model_api import *


class tx_dta_csfp_categorically_eligible(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    label = "Texas CSFP categorical income eligibility"
    defined_for = StateCode.TX
    reference = (
        # PDF page 5: Revision Notice No. 25-01, initially released March 7, 2025
        "https://squaremeals.org/Portals/8/FND%20Forms/Program%20Handbooks/CSFP%20Handbook%20-%20Revision%2026-01_260410.pdf?ver=3FT7pEksLo-VsT-2nikPsA%3d%3d#page=5",
        # PDF pages 14-15
        "https://squaremeals.org/Portals/8/FND%20Forms/Program%20Handbooks/CSFP_Section_3_Managing_Program_V700_260410.pdf?ver=hmAK7EiGlUy3lzXNdvcXMQ%3D%3D#page=14",
        "https://www.ecfr.gov/current/title-7/section-247.9#p-247.9(b)",
    )

    def formula(person, period, parameters):
        # Use month end: Texas added the list on March 7, 2025, and a senior
        # certified later that month gets the March package.
        p = parameters(period.stop).gov.states.tx.dta.csfp
        if not p.categorical_eligibility:
            return person.filled_array(False)

        unit = person.spm_unit
        snap = unit("receives_snap", period) | (unit("snap", period) > 0)
        snap_participant = snap & ~person("is_snap_excluded_member", period)
        ssi = person("receives_ssi", period) | (person("ssi", period) > 0)
        extra_help = person("receives_medicare_part_d_low_income_subsidy", period)
        # MSP eligibility does not establish enrollment.
        return snap_participant | ssi | extra_help
