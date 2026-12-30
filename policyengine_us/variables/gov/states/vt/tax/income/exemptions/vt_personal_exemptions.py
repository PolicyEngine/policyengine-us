from policyengine_us.model_api import *


class vt_personal_exemptions(Variable):
    value_type = float
    entity = TaxUnit
    label = "Vermont personal exemptions"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.VT
    reference = (
        "https://tax.vermont.gov/sites/tax/files/documents/IN-111-2022.pdf",
        "https://legislature.vermont.gov/statutes/section/32/151/05811",
    )

    def formula(tax_unit, period, parameters):
        p = parameters(period).gov.states.vt.tax.income.exemption
        is_joint = tax_unit("tax_unit_is_joint", period)
        elsewhere_head = tax_unit("head_is_dependent_elsewhere", period)
        elsewhere_spouse = tax_unit("spouse_is_dependent_elsewhere", period)
        eligible_head = (~elsewhere_head).astype(int)
        eligible_spouse = (~elsewhere_spouse).astype(int)
        eligible_count = eligible_head + (eligible_spouse * is_joint)
        # add number of other dependents claimed on federal Form 1040 (line 5c).
        # 32 V.S.A. 5811(21)(C): "no exemption may be claimed" for a dependent
        # individual, and under IRC 152(b)(1) a return on which the filer (or,
        # if joint, either spouse) can be claimed as a dependent has no
        # dependents, unless the would-be claimant meets the filing exception
        # (Publication 501).
        filer_is_dependent = tax_unit(
            "head_or_spouse_is_dependent_elsewhere_without_filing_exception", period
        )
        person = tax_unit.members
        lost = person("is_tax_unit_dependent", period) & ~person(
            "meets_irc_152_dependent_tests", period
        )
        counted = tax_unit("tax_unit_count_dependents", period) - tax_unit.sum(lost)
        dependents = where(filer_is_dependent, 0, max_(0, counted))
        total_exemption_count = eligible_count + dependents
        return total_exemption_count * p.personal
