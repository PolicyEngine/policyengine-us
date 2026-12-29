from policyengine_us.model_api import *


class rrc_cares_qualifying_children_with_valid_ssn(Variable):
    value_type = int
    entity = TaxUnit
    definition_period = YEAR
    label = "Count of CTC qualifying children with valid SSN for CARES RRC"
    reference = (
        "https://uscode.house.gov/us/usc/t26/s6428/#a-2",
        "https://uscode.house.gov/us/usc/t26/s6428/#g-1-C",
        "https://uscode.house.gov/us/usc/t26/s6428A/#g-3",
    )

    def formula(tax_unit, period, parameters):
        person = tax_unit.members
        # IRC 6428(a)(2) counts each "qualifying child (within the meaning of
        # section 24(c))", so the CTC filer identification requirements do not
        # apply; IRC 6428(g) sets the rebate's own identification rules. The
        # variable below also applies the CTC child social security number
        # rule and the IRC 152(b)(1) dependent-filer rule.
        is_ctc_qualifying_child = person(
            "ctc_qualifying_child_ignoring_filer_identification", period
        )
        # IRC 6428(g)(3) and 6428A(g)(4) use section 24(h)(7)'s definition of an
        # SSN.
        has_valid_ssn = person("has_ssn_valid_for_work", period)
        return tax_unit.sum(is_ctc_qualifying_child & has_valid_ssn)
