from policyengine_us.model_api import *
from policyengine_us.variables.household.income.person.dependent_care_employer_benefits import (
    form_2441_line_15,
)


class taxable_dependent_care_benefits(Variable):
    value_type = float
    entity = Person
    label = "Taxable dependent care benefits"
    documentation = (
        "Employer dependent care benefits above the IRC 129 exclusion (Form "
        "2441 line 26, reported on Form 1040 line 1e from 2022). Box 1 wages "
        "leave out all of dependent_care_employer_benefits, so this adds "
        "back the part the filer received and cannot exclude: Form 2441 line "
        "15 (line 12 benefits less amounts forfeited or carried forward) "
        "less the exclusion. Part III covers benefits the filer, or a spouse "
        "filing jointly, received (Form 2441 instructions, page 1), so the "
        "members whose is_tax_unit_dependent is False split the return's "
        "amount by their own line 15. With roles computed, those are the "
        "head and spouse; a member left unflagged when is_tax_unit_dependent "
        "is entered for only some members also counts, as does a spouse on "
        "a unit that an explicit filing_status or tax_unit_married input "
        "makes non-joint. A tax unit "
        "dependent's amount is line 26 of their own Form "
        "2441 and stays off this return. The model holds no qualifying "
        "person for a dependent's own return (IRC 152(b)(1) rules out the "
        "ordinary under-13 branch of 21(b)(1)(A)), so their exclusion is "
        "zero and their line 26 is their own line 15; a dependent whose "
        "return has a qualifying person, such as one under IRC 21(b)(1)(B) "
        "or (C), supplies their line 26. A person's supplied taxable_dependent_care_benefits_reported of "
        "zero or more replaces their computed amount; the exclusion and the "
        "child and dependent care credit stay computed, though the credit's "
        "rate and its tax-liability limit follow adjusted gross income and "
        "tax before credits, which include this amount for anyone who is "
        "not a tax unit dependent; the Part II earned-income limit does not "
        "(#11226). "
        "Supply taxable_dependent_care_benefits_reported rather than setting "
        "this variable: an input here replaces the formula for every person "
        "in the simulation that year, and people without a value get zero."
    )
    unit = USD
    definition_period = YEAR
    reference = (
        # IRC 129(a)(1) (the exclusion) and 129(a)(2)(B) (the excess is
        # gross income).
        "https://www.law.cornell.edu/uscode/text/26/129#a",
        # Form 2441 Part III, line 26: taxable benefits, to Form 1040 line 1e.
        "https://www.irs.gov/pub/irs-prior/f2441--2025.pdf#page=2",
        # Purpose of form: benefits "you (or your spouse if filing jointly)"
        # received.
        "https://www.irs.gov/pub/irs-prior/i2441--2025.pdf#page=1",
        # IRC 152(b)(1): a dependent is "treated as having no dependents".
        "https://www.law.cornell.edu/uscode/text/26/152#b_1",
    )

    def formula(person, period, parameters):
        tax_unit = person.tax_unit
        # Each person's part of Form 2441 line 15: line 12 benefits less
        # amounts forfeited or carried forward (line 14).
        line_15 = form_2441_line_15(person, period)
        # This return's Part III leaves out tax unit dependents, as
        # irs_gross_income does.
        filer = ~person("is_tax_unit_dependent", period)
        filer_line_15 = line_15 * filer
        # The tax_unit projector returns each member's unit-level value.
        unit_line_15 = tax_unit.sum(filer_line_15)
        exclusion = tax_unit("dependent_care_assistance_exclusion", period)
        # Line 26: line 15 less the line 25 exclusion. Line 22 (benefits from
        # the filer's own business) is zero for employee benefits.
        unit_taxable = max_(unit_line_15 - exclusion, 0)
        share = np.divide(
            filer_line_15,
            unit_line_15,
            out=np.zeros_like(line_15),
            where=unit_line_15 > 0,
        )
        # A tax unit dependent's own Form 2441: with no qualifying person on
        # their return (IRC 152(b)(1) rules out the under-13 branch of
        # 21(b)(1)(A)), lines 16 and 25 are zero and line 26 is their own
        # line 15.
        computed = where(filer, unit_taxable * share, line_15)
        # A supplied line 26 amount of zero or more replaces this person's
        # computed amount; a negative amount, such as the default -1, means
        # not supplied.
        reported = person("taxable_dependent_care_benefits_reported", period)
        return where(reported >= 0, reported, computed)
