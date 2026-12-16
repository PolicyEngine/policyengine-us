from policyengine_us.model_api import *
from policyengine_us.tools.tanf import tanf_status_reports


class in_tanf_enrolled(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Enrolled in Indiana TANF"
    definition_period = MONTH
    defined_for = StateCode.IN
    reference = "https://www.in.gov/fssa/dfr/files/3400.pdf#page=42"

    def formula(spm_unit, period, parameters):
        return spm_unit("is_tanf_enrolled", period)

    def formula_2011_10_01(spm_unit, period, parameters):
        enrollment = spm_unit("is_tanf_enrolled", period)
        report = next(tanf_status_reports(spm_unit, "is_tanf_enrolled", period), None)
        if report is None:
            return enrollment
        if report[0].start == period.start:
            return report[1]

        # A later positive receipt can reopen a case. A month with no
        # cash payment can still be an enrolled month.
        enrollment_period, enrolled = report
        reopened = spm_unit.filled_array(False)
        for receipt_period, received in tanf_status_reports(
            spm_unit, "receives_tanf", period
        ):
            if receipt_period.start <= enrollment_period.start:
                break
            reopened |= received
        return enrolled | reopened
