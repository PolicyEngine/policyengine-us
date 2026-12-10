from policyengine_us.model_api import *


class vt_ui(Variable):
    value_type = float
    entity = Person
    label = "Vermont Unemployment Insurance"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://legislature.vermont.gov/statutes/section/21/017/01340",
        "https://legislature.vermont.gov/statutes/section/21/017/01343",
    )
    defined_for = "vt_ui_monetarily_eligible"

    # Not modeled: alternate and extended base periods; non-monetary eligibility;
    # disqualifications and the misconduct MBA; the § 1338(d)(2) exclusion of
    # wages from an employer that separated the claimant for gross misconduct;
    # the § 1301(17)(D) bar on reusing base-period wages from a prior valid claim;
    # the § 1338a(b) holiday-pay rule; nearest-dollar rounding of countable
    # earnings before July 2025; pension, severance, and workers' compensation
    # offsets; the handbook's 35-hour/full-employment rule (no weekly hours
    # input); Extended Benefits; training extensions; work sharing; and the
    # benefit-year expiration. Vermont has no waiting week in present law.
    #
    # Coverage: parameters start with the benefit week beginning July 3, 2022.
    # Annual periods use the values in effect on January 1, so the program runs
    # from 2023 and the $25 weekly addition under Act 183 Secs. 52d-52e first
    # applies in 2027.
    #
    # Microsimulation limitation: claim-level wage and unemployment inputs default
    # to 0 and are not imputed, so this program is inert in dataset runs.

    def formula(person, period, parameters):
        weekly_payable = person("vt_ui_weekly_payable", period)
        weeks_unemployed = person("weeks_unemployed", period)
        mba = person("vt_ui_maximum_benefit_amount", period)
        # § 1340 caps total dollars, not weeks. The handbook confirms that unpaid
        # partial-benefit dollars remain available for later weeks in the benefit year.
        return min_(weeks_unemployed * weekly_payable, mba)
