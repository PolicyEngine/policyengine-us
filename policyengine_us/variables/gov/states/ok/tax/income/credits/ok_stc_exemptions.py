from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person.is_qualifying_relative_dependent import (
    unclaimable_unrelated_person,
)


class ok_stc_exemptions(Variable):
    value_type = int
    entity = TaxUnit
    label = "Oklahoma sales tax credit allowable personal exemptions"
    definition_period = YEAR
    documentation = (
        "Personal exemptions that count toward the Oklahoma sales tax credit: "
        "the federal personal exemptions (68 O.S. 5011(D) and 2358), less any "
        "for an inmate in state prison after a felony conviction at any point "
        "in the year. custody_authority identifies who held the person."
    )
    reference = (
        # 68 O.S. 5011(D)(2) and (E): no exemption for an inmate in the custody
        # of the Department of Corrections during all or any part of the year.
        "https://www.oscn.net/applications/oscn/DeliverDocument.asp?CiteID=93282",
        # OAC 710:50-15-96(g)(3) (inmates).
        # PDF page 83
        "https://oklahoma.gov/content/dam/ok/en/tax/documents/resources/rules-and-policies/agency-rules/2026/Chapter50-Income-2026.pdf#page=83",
        # 2026 Form 538-S, page 3, Exceptions.
        "https://oklahoma.gov/content/dam/ok/en/tax/documents/forms/individuals/current/538-S.pdf#page=3",
    )
    defined_for = StateCode.OK

    def formula(tax_unit, period, parameters):
        person = tax_unit.members
        # Match the members counted by exemptions_count (IRC 151 and 152).
        filer = person("is_tax_unit_head_or_spouse", period)
        claimable = person("claimable_as_dependent_on_another_return", period)
        dependent = person("is_tax_unit_dependent", period)
        claimable_filer = tax_unit.project(
            tax_unit("head_or_spouse_is_dependent_elsewhere", period)
        )
        no_dependents = tax_unit.project(
            tax_unit(
                "head_or_spouse_is_dependent_elsewhere_without_filing_exception",
                period,
            )
        )
        counted = where(
            claimable_filer,
            (filer & ~claimable) | (dependent & ~no_dependents),
            ~unclaimable_unrelated_person(person, period, parameters),
        )
        # 68 O.S. § 5011(D)(2) names only people in Department of Corrections
        # custody after a felony conviction. is_incarcerated also covers
        # county jails and federal prisons.
        inmate = False
        for month in period.get_subperiods(MONTH):
            incarcerated = person("is_incarcerated", month)
            authority = person("custody_authority", month)
            inmate = inmate | (
                incarcerated
                & (authority == authority.possible_values.STATE_CORRECTIONS)
            )
        # The last pass is December. Anyone in custody then with no stated
        # authority counts as an inmate regardless of the other months.
        inmate = inmate | (
            incarcerated & (authority == authority.possible_values.NOT_STATED)
        )
        # Section 5011(D) excludes only the blind and age exemptions, inmates
        # and part-year nonresidents. A spouse who died during the year keeps
        # the exemption the Income Tax Act allows on the survivor's joint
        # return, so it counts here too. OAC 710:50-15-96(g)(5) drops it; a
        # register candidate records the choice. A return whose filers all
        # died has no claimant under 5011(C) (ok_stc).
        excluded = counted & inmate
        return max_(
            tax_unit("exemptions_count", period) - tax_unit.sum(excluded),
            0,
        )
