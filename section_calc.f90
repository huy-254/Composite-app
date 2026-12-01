program section_calc
    !! Cross-section properties along the span (see section.f90).
    !!
    !! Input (stdin, list-directed, SI units, lengths of layers/widths in m):
    !!   n_stations n_zones mode             (mode 0: properties, 1: + stresses, 2: + ply detail)
    !!   E1 E2 G12 nu12 rho t                    (UD ply)
    !!   E G nu rho                              (core)
    !!   XT XC YT YC S                           (UD strengths, Pa)
    !!   XT XC YT YC S                           (core strengths, Pa)
    !!   x_spar_1 x_spar_2                       (fractions of chord)
    !!   n_up, then n_up lines "x z"             (upper surface, fractions of chord, x ascending)
    !!   n_lo, then n_lo lines "x z"             (lower surface)
    !!   for each zone:
    !!     reinf d_reinf_1 d_reinf_2 d_side_cap_1 d_side_cap_2
    !!     for each of the 11 components (skin, skin_reinf, spar_1, spar_2, cap_1_u, cap_1_l,
    !!                                     cap_2_u, cap_2_l, side_cap_1, side_cap_2, rib):
    !!       n_layers core_thickness
    !!       n_layers material codes (1 = UD, 2 = core)
    !!       n_layers angles (deg)
    !!   n_stations lines: y chord x_LE rib_spacing(fraction of chord) zone
    !!       mode >= 1: followed on the same line by M_b F_shear M_t F_net has_next c_next x_LE_next
    !!                  spar_1_up_next spar_1_low_next spar_2_up_next spar_2_low_next dy
    !!
    !! Output: one line per station: y chord x_LE followed by the NOUT values of section_props,
    !! and for mode >= 1 the NSOUT stress values. Mode 2 also prints the ply-by-ply detail.
    use section_module
    implicit none
    integer :: ns, nz, nup, nlo, i, c, z, zone, mode
    real(8) :: ud(6), core(4), x_spar_1, x_spar_2, y, chord, x_le, rib_sp, out(NOUT)
    real(8) :: ud_str(5), core_str(5), ldat(13), lin(12), sout(NSOUT)
    real(8), allocatable :: xup(:), zup(:), xlo(:), zlo(:)
    integer, allocatable :: nlay(:,:), code(:,:,:), reinf(:)
    real(8), allocatable :: ang(:,:,:), coret(:,:), d_reinf(:,:), d_side(:,:)

    read(*,*) ns, nz, mode
    read(*,*) ud
    read(*,*) core
    read(*,*) ud_str
    read(*,*) core_str
    read(*,*) x_spar_1, x_spar_2
    read(*,*) nup
    allocate(xup(nup), zup(nup))
    do i = 1, nup
        read(*,*) xup(i), zup(i)
    end do
    read(*,*) nlo
    allocate(xlo(nlo), zlo(nlo))
    do i = 1, nlo
        read(*,*) xlo(i), zlo(i)
    end do
    allocate(nlay(NCOMP, nz), code(MAXL, NCOMP, nz), ang(MAXL, NCOMP, nz), coret(NCOMP, nz))
    allocate(reinf(nz), d_reinf(2, nz), d_side(2, nz))
    code = 1
    ang = 0.0d0
    do z = 1, nz
        read(*,*) reinf(z), d_reinf(1, z), d_reinf(2, z), d_side(1, z), d_side(2, z)
        do c = 1, NCOMP
            read(*,*) nlay(c, z), coret(c, z)
            if (nlay(c, z) < 1 .or. nlay(c, z) > MAXL) then
                write(0,*) 'Error: bad number of layers in zone', z, ' component', c
                stop 1
            end if
            read(*,*) code(1:nlay(c, z), c, z)
            read(*,*) ang(1:nlay(c, z), c, z)
        end do
    end do
    do i = 1, ns
        ldat = 0.0d0
        if (mode >= 1) then
            read(*,*) y, chord, x_le, rib_sp, zone, lin
            ldat(1:11) = lin(1:11)
            ldat(12) = x_le
            ldat(13) = lin(12)
        else
            read(*,*) y, chord, x_le, rib_sp, zone
        end if
        call section_props(nup, xup, zup, nlo, xlo, zlo, x_spar_1, x_spar_2, ud, core, &
                           nlay(:, zone), code(:, :, zone), ang(:, :, zone), coret(:, zone), reinf(zone), &
                           d_reinf(:, zone), d_side(:, zone), chord, rib_sp, out, mode, ldat, ud_str, core_str, sout)
        if (mode >= 1) then
            write(*,'(3ES17.9,40ES17.9,55ES17.9)') y, chord, x_le, out, sout
        else
            write(*,'(3ES17.9,40ES17.9)') y, chord, x_le, out
        end if
    end do
end program section_calc
