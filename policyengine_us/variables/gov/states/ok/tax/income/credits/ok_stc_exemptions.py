from policyengine_us.model_api import *


class ok_stc_exemptions(Variable):
    value_type = int
    entity = TaxUnit
    label = "Oklahoma sales tax credit allowable personal exemptions"
    definition_period = YEAR
    documentation = (
        "Personal exemptions that count toward the Oklahoma sales tax credit: "
        "the federal personal exemptions (68 O.S. 5011(D) and 2358), less any "
        "for a person who was an inmate at some point in the year."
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
        # Which members exemptions_count counts: every member, unless a filer
        # can be claimed as a dependent elsewhere (IRC 151(d)(2), 152(b)(1)).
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
            True,
        )
        # 68 O.S. 5011(D)(2): no exemption for a person who "during all or any
        # part of the calendar year" was an inmate in the custody of the
        # Department of Corrections.
        inmate = any_month(person, period, ["is_incarcerated"])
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
