from numpy import where


def hud_family_size(spm_unit, period):
    # When another unit supplies a size, a blank entry reads as zero.
    size = spm_unit("spm_unit_size", period)
    return where(size > 0, size, spm_unit.nb_persons())
