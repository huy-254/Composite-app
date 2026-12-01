program section_calc
    !! Cross-section properties along the span (see section.f90).
    !!
    !! Input (stdin, list-directed, SI units, lengths of layers/widths in m):
    !!   n_stations n_zones
    !!   E1 E2 G12 nu12 rho t                    (UD ply)
    !!   E G nu rho                              (core)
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
    !!
    !! Output: one line per station: y chord x_LE followed by the NOUT values of section_props.
    use section_module
    implicit none
    integer :: ns, nz, nup, nlo, i, c, z, zone
    real(8) :: ud(6), core(4), x_spar_1, x_spar_2, y, chord, x_le, rib_sp, out(NOUT)
    real(8), allocatable :: xup(:), zup(:), xlo(:), zlo(:)
    integer, allocatable :: nlay(:,:), code(:,:,:), reinf(:)
    real(8), allocatable :: ang(:,:,:), coret(:,:), d_reinf(:,:), d_side(:,:)

    read(*,*) ns, nz
    read(*,*) ud
    read(*,*) core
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
        read(*,*) y, chord, x_le, rib_sp, zone
        call section_props(nup, xup, zup, nlo, xlo, zlo, x_spar_1, x_spar_2, ud, core, &
                           nlay(:, zone), code(:, :, zone), ang(:, :, zone), coret(:, zone), reinf(zone), &
                           d_reinf(:, zone), d_side(:, zone), chord, rib_sp, out)
        write(*,'(3ES17.9,40ES17.9)') y, chord, x_le, out
    end do
end program section_calc
