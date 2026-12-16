from policyengine_us.model_api import *


class pell_grant_min_fpg_percent_limit(Variable):
    value_type = float
    unit = "/1"
    entity = Person
    definition_period = YEAR
    label = "The maximum FPG percent to qualify for the minimum Pell Grant"
    reference = (
        "https://www.law.cornell.edu/uscode/text/20/1070a#b_1_C",
        "https://www.law.cornell.edu/uscode/text/20/1087vv#j_2",
        # PDF pages 30, 48-49
        "https://fsapartners.ed.gov/sites/default/files/2024-01/20242025FAFSAPellEligibilityandSAIGuide.pdf#page=30",
    )

    def formula(person, period, parameters):
        limits = parameters(period).gov.ed.pell_grant.sai.fpg_fraction.min_pell_limits
        # Appendix G, Table 9. Use tax unit size as the FAFSA family size.
        # A dependent other than a spouse can be a supported adult relative.
        married = person.tax_unit("tax_unit_married", period)
        size = person.tax_unit("tax_unit_size", period)
        has_dependents = size >= where(married, 3, 2)

        # Table 10 and 20 USC 1070a(a)(2)(D). The return belongs to the
        # student for independent students and the parents otherwise.
        status = person.tax_unit("filing_status", period)
        single_parent = ~married & (
            (status == status.possible_values.HEAD_OF_HOUSEHOLD)
            | (status == status.possible_values.SURVIVING_SPOUSE)
            | person.tax_unit("eitc_eligible", period)
        )
        dependent = person("is_tax_unit_dependent", period)
        return select(
            [dependent & single_parent, dependent, ~has_dependents, single_parent],
            [
                limits.DEPENDENT_SINGLE,
                limits.DEPENDENT_NOT_SINGLE,
                limits.INDEPENDENT_NOT_PARENT,
                limits.INDEPENDENT_SINGLE,
            ],
            default=limits.INDEPENDENT_NOT_SINGLE,
        )
