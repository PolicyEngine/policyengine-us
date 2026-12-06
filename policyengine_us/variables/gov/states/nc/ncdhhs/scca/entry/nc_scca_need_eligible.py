from policyengine_us.model_api import *


class nc_scca_need_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Meets the North Carolina Subsidized Child Care Assistance need for care"
    definition_period = MONTH
    defined_for = StateCode.NC
    reference = (
        "http://reports.oah.state.nc.us/ncac/title%2010a%20-%20health%20and%20human%20services/chapter%2010%20-%20subsidized%20child%20care/10a%20ncac%2010%20.0905.pdf",
        "http://reports.oah.state.nc.us/ncac/title%2010a%20-%20health%20and%20human%20services/chapter%2010%20-%20subsidized%20child%20care/10a%20ncac%2010%20.0906.pdf",
        "http://reports.oah.state.nc.us/ncac/title%2010a%20-%20health%20and%20human%20services/chapter%2010%20-%20subsidized%20child%20care/10a%20ncac%2010%20.0907.pdf",
        # PDF pages 2-16
        "https://policies.ncdhhs.gov/wp-content/uploads/Chapter-5-CN-25-3-Establishing-Need-and-Plan-of-Care.pdf#page=2",
    )

    def formula(spm_unit, period, parameters):
        has_eligible_child = spm_unit.any(
            spm_unit.members("nc_scca_child_eligible", period)
        )
        caretaker_need = spm_unit("nc_scca_caretaker_need_eligible", period)
        other_need = spm_unit("meets_ccdf_activity_test", period.this_year)
        child_need = spm_unit.any(
            spm_unit.members("nc_scca_child_need_eligible", period)
        )
        return (has_eligible_child & (caretaker_need | other_need)) | child_need
