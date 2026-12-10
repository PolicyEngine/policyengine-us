from policyengine_us.model_api import has_input_for_period


def reported_tanf_status(spm_unit, variable, month):
    if has_input_for_period(spm_unit.simulation, variable, month):
        return spm_unit(variable, month)
    return False


def current_tanf_enrollment(spm_unit, month):
    if has_input_for_period(spm_unit.simulation, "is_tanf_enrolled", month):
        return spm_unit("is_tanf_enrolled", month)
    return reported_tanf_status(spm_unit, "receives_tanf", month)
