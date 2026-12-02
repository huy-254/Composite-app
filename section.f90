module section_module
    !! Cross-section properties of the three-cell thin-walled composite wing section.
    !! Port of the property part of cross_section_analysis_CW.m (same variable names).
    !! All lengths with suffix-free names are fractions of the chord (as in the MATLAB code);
    !! layer thicknesses and the absolute widths given in the input are in metres.
    !!
    !! The shear centre, GJ and kappa*G*A do not depend on the size of the load (the shear
    !! flows scale with the shear force), so they are computed with a unit shear force / torque.
    use laminate_module
    implicit none
    private
    public :: NCOMP, MAXL, NOUT, NSOUT, NCHECK, section_props

    integer, parameter :: NCOMP = 11      ! skin, skin_reinf, spar_1, spar_2, cap_1_u, cap_1_l,
                                          ! cap_2_u, cap_2_l, side_cap_1, side_cap_2, rib
    integer, parameter :: MAXL = 400      ! max layers per component
    integer, parameter :: NOUT = 40       ! number of output values per station
    integer, parameter :: NCHECK = 18     ! Tsai-Hill checks (component, upper/lower or front/rear)
    integer, parameter :: NSOUT = 2 * NCHECK + 19   ! stress output values per station

    integer, parameter :: SKIN = 1, REINF = 2, SPAR1 = 3, SPAR2 = 4, CAP1U = 5, CAP1L = 6, &
                          CAP2U = 7, CAP2L = 8, SIDE1 = 9, SIDE2 = 10, RIB = 11

contains

    subroutine interp1(xd, yd, n, x, y)
        !! Linear interpolation, xd ascending (as MATLAB interp1 inside the data range)
        integer, intent(in) :: n
        real(8), intent(in) :: xd(n), yd(n), x
        real(8), intent(out) :: y
        integer :: k
        if (x <= xd(1)) then
            y = yd(1)
            return
        end if
        if (x >= xd(n)) then
            y = yd(n)
            return
        end if
        do k = 1, n - 1
            if (x <= xd(k+1)) exit
        end do
        y = yd(k) + (yd(k+1) - yd(k)) * (x - xd(k)) / (xd(k+1) - xd(k))
    end subroutine interp1


    subroutine solve(n, M, b, x)
        !! Gaussian elimination with partial pivoting: M x = b
        integer, intent(in) :: n
        real(8), intent(in) :: M(n,n), b(n)
        real(8), intent(out) :: x(n)
        real(8) :: A(n,n), r(n), tmp(n), f, t
        integer :: i, j, p
        A = M
        r = b
        do i = 1, n
            p = i - 1 + maxloc(abs(A(i:n, i)), dim=1)
            if (p /= i) then
                tmp = A(i,:); A(i,:) = A(p,:); A(p,:) = tmp
                t = r(i); r(i) = r(p); r(p) = t
            end if
            do j = i + 1, n
                f = A(j,i) / A(i,i)
                A(j,:) = A(j,:) - f * A(i,:)
                r(j) = r(j) - f * r(i)
            end do
        end do
        do i = n, 1, -1
            x(i) = (r(i) - sum(A(i, i+1:n) * x(i+1:n))) / A(i,i)
        end do
    end subroutine solve


    subroutine inverse3(M, Minv)
        real(8), intent(in) :: M(3,3)
        real(8), intent(out) :: Minv(3,3)
        real(8) :: e(3), col(3)
        integer :: j
        do j = 1, 3
            e = 0.0d0
            e(j) = 1.0d0
            call solve(3, M, e, col)
            Minv(:, j) = col
        end do
    end subroutine inverse3


    subroutine layer_arrays(nl, code, ang, coret, ud, core, E1, E2, G12, nu, th, t, rho)
        !! Layer properties of one component. code 1 = UD ply, 2 = core.
        integer, intent(in) :: nl, code(:)
        real(8), intent(in) :: ang(:), coret, ud(6), core(4)
        real(8), intent(out) :: E1(nl), E2(nl), G12(nl), nu(nl), th(nl), t(nl), rho(nl)
        integer :: i
        do i = 1, nl
            th(i) = ang(i)
            if (code(i) == 1) then
                E1(i) = ud(1); E2(i) = ud(2); G12(i) = ud(3); nu(i) = ud(4); rho(i) = ud(5); t(i) = ud(6)
            else
                E1(i) = core(1); E2(i) = core(1); G12(i) = core(2); nu(i) = core(3); rho(i) = core(4)
                t(i) = coret
            end if
        end do
    end subroutine layer_arrays


    subroutine membrane(nl, E1, E2, G12, nu, th, t, Ex, Ey, G, S)
        !! Effective in-plane moduli of a laminate: Q = A/t, S = inv(Q)
        integer, intent(in) :: nl
        real(8), intent(in) :: E1(nl), E2(nl), G12(nl), nu(nl), th(nl), t(nl)
        real(8), intent(out) :: Ex, Ey, G, S(3,3)
        real(8) :: A(3,3), B(3,3), D(3,3)
        call laminate(E1, E2, th, t, G12, nu, 0.0d0, A, B, D)
        call inverse3(A / sum(t), S)
        Ex = 1.0d0 / S(1,1)
        Ey = 1.0d0 / S(2,2)
        G = 1.0d0 / S(3,3)
    end subroutine membrane


    subroutine tsai_hill_layers(nl, code, E1, E2, G12, nu, th, ud_str, core_str, strain, f, sig)
        !! Tsai-Hill index of each layer for a laminate strain (eps_x, eps_y, gamma_xy) - THstrength.m
        integer, intent(in) :: nl, code(:)
        real(8), intent(in) :: E1(nl), E2(nl), G12(nl), nu(nl), th(nl), ud_str(5), core_str(5), strain(3)
        real(8), intent(out) :: f(nl), sig(3, nl)
        real(8) :: Sc(3,3), Qs(3,3), T(3,3), e(3), st(5), X, Y, cs, sn, r
        integer :: i
        do i = 1, nl
            Sc = reshape([1/E1(i), -nu(i)/E1(i), 0.0d0, -nu(i)/E1(i), 1/E2(i), 0.0d0, 0.0d0, 0.0d0, 1/G12(i)], [3, 3])
            call inverse3(Sc, Qs)
            r = th(i) * atan(1.0d0) * 4 / 180
            cs = cos(r)
            sn = sin(r)
            T = reshape([cs**2, sn**2, -cs*sn, sn**2, cs**2, cs*sn, 2*cs*sn, -2*cs*sn, cs**2 - sn**2], [3, 3])
            e = strain
            e(3) = e(3) / 2
            e = matmul(T, e)
            e(3) = e(3) * 2
            sig(:, i) = matmul(Qs, e)
            if (code(i) == 1) then
                st = ud_str
            else
                st = core_str
            end if
            ! st = (X tension, X compression, Y tension, Y compression, S)
            if (sig(1, i) > 0) then
                X = st(1)
            else
                X = st(2)
            end if
            if (sig(2, i) > 0) then
                Y = st(3)
            else
                Y = st(4)
            end if
            f(i) = sqrt((sig(1, i) / X)**2 - sig(1, i) * sig(2, i) / X**2 + (sig(2, i) / Y)**2 + (sig(3, i) / st(5))**2)
        end do
    end subroutine tsai_hill_layers


    subroutine plate_D(nl, E1, E2, G12, nu, th, t, D)
        !! D matrix (h0 = 0), layers in the order of laminate.m (layer 1 on top)
        integer, intent(in) :: nl
        real(8), intent(in) :: E1(nl), E2(nl), G12(nl), nu(nl), th(nl), t(nl)
        real(8), intent(out) :: D(3,3)
        real(8) :: A(3,3), B(3,3)
        call laminate(E1(nl:1:-1), E2(nl:1:-1), th(nl:1:-1), t(nl:1:-1), G12(nl:1:-1), nu(nl:1:-1), 0.0d0, A, B, D)
    end subroutine plate_D


    function buckling_ratio(D, a, b, N, mmax) result(r)
        !! smallest N_cr/N over m = 1..mmax half-waves (n = 1), simply supported plate a x b
        real(8), intent(in) :: D(3,3), a, b, N
        integer, intent(in) :: mmax
        real(8) :: r, R0, Ncr, pi
        integer :: m
        pi = atan(1.0d0) * 4
        R0 = a / b
        r = 1.0d6
        do m = 1, mmax
            Ncr = (pi**2 / m**2 / a**2) * (D(1,1) * m**4 + 2 * (D(1,2) + 2 * D(3,3)) * (m * R0)**2 + D(2,2) * R0**4)
            if (Ncr / N < r) r = Ncr / N
        end do
    end function buckling_ratio


    real(8) function von_mises(s1, s2, t)
        real(8), intent(in) :: s1, s2, t
        von_mises = sqrt(s1**2 + s2**2 - s1 * s2 + 3 * t**2)
    end function von_mises


    function cap_EI(nl, E1, E2, G12, nu, th, t, h0, width) result(EI)
        !! Bending stiffness (N.m^2) of a spar cap about the neutral axis, from its D matrix
        !! with the reference plane shifted by h0 (m). The layers are passed in reverse order
        !! so that layer 1 of the MATLAB stack is the top one, as in laminate.m.
        integer, intent(in) :: nl
        real(8), intent(in) :: E1(nl), E2(nl), G12(nl), nu(nl), th(nl), t(nl), h0, width
        real(8) :: EI, A(3,3), B(3,3), D(3,3), Dinv(3,3)
        call laminate(E1(nl:1:-1), E2(nl:1:-1), th(nl:1:-1), t(nl:1:-1), G12(nl:1:-1), nu(nl:1:-1), &
                      h0, A, B, D)
        call inverse3(D, Dinv)
        EI = 1.0d0 / Dinv(1,1) * width
    end function cap_EI


    subroutine section_props(nup, xup, zup, nlo, xlo, zlo, x_spar_1, x_spar_2, ud, core, &
                             nlay, code, ang, coret, has_reinf, d_reinf_abs, d_side_abs, &
                             scale, rib_spacing, out, mode, ldat, ud_str, core_str, sout)
        !! Properties of one cross-section.
        !! xup/zup, xlo/zlo: airfoil upper/lower surface (fractions of chord, x ascending)
        !! ud = (E1, E2, G12, nu12, rho, t) of the UD ply; core = (E, G, nu, rho)
        !! nlay/code/ang/coret: layer stack of each component (ang in degrees, coret in m)
        !! has_reinf: 1 if the skin has reinforcement strips; d_reinf_abs, d_side_abs: widths (m)
        !! scale: chord (m); rib_spacing: rib spacing as a fraction of the chord
        integer, intent(in) :: nup, nlo, nlay(NCOMP), code(MAXL, NCOMP), has_reinf
        real(8), intent(in) :: xup(nup), zup(nup), xlo(nlo), zlo(nlo), x_spar_1, x_spar_2
        real(8), intent(in) :: ud(6), core(4), ang(MAXL, NCOMP), coret(NCOMP)
        real(8), intent(in) :: d_reinf_abs(2), d_side_abs(2), scale, rib_spacing
        real(8), intent(out) :: out(NOUT)
        !! mode 0: properties only; 1: also stresses (sout); 2: also print the ply-by-ply detail
        !! ldat = (M_b, F_shear, M_t, F_dist - n*g*m, has_next, c_next, x_LE_next, spar_1_up_next,
        !!         spar_1_low_next, spar_2_up_next, spar_2_low_next, x_LE, dy)
        integer, intent(in) :: mode
        real(8), intent(in) :: ldat(13), ud_str(5), core_str(5)
        real(8), intent(out) :: sout(NSOUT)
        real(8) :: Slam(3, 3, NCOMP), kappa, sig_u_skin, sig_l_skin, sig_u_sr, sig_l_sr
        real(8) :: sig_u_s1, sig_l_s1, sig_u_s2, sig_l_s2, sig_c1u, sig_c1l, sig_c2u, sig_c2l
        real(8) :: sig_us1, sig_ls1, sig_us2, sig_ls2, dzu1, dzl1, dzu2, dzl2, dx1, dx2, dF, dMt, Fs, Mt, cn
        real(8) :: qq(3), tau_skin, tau_c1u, tau_c1l, tau_c2u, tau_c2l, tau_sr, tau_side1, tau_side2
        real(8) :: tau_s1, tau_s2, a_rib, S_rib, compr, rib_tau, strain(3), fl(MAXL), sg(3, MAXL), Dm(3,3)
        real(8) :: N_c, Mb, Fnet, Ez_s1, Ez_s2, Ez_rib, chk(3, NCHECK), q4(4), Qb4(4)
        integer :: chkc(NCHECK), ii, nl2

        real(8) :: E1(MAXL, NCOMP), E2(MAXL, NCOMP), G12(MAXL, NCOMP), nu(MAXL, NCOMP)
        real(8) :: th(MAXL, NCOMP), tl(MAXL, NCOMP), rho(MAXL, NCOMP)
        real(8) :: tc(NCOMP), rho_t(NCOMP), rho_avg(NCOMP), Ex(NCOMP), Ey(NCOMP), Gc(NCOMP)
        real(8) :: up(101), lp(101), xg(101), eu(100), el(100), x_el(100)
        real(8) :: z_skin_u(100), z_skin_l(100)
        real(8) :: t_skin, t_skin_reinf, t_spar_1, t_spar_2, t_cap_1_u, t_cap_1_l, t_cap_2_u, t_cap_2_l
        real(8) :: t_side_cap_1, t_side_cap_2, t_rib, d_cap_1, d_cap_2, d_side_cap_1, d_side_cap_2
        real(8) :: d_reinf_1, d_reinf_2, t_s_e
        real(8) :: slope_u_1, slope_l_1, slope_u_2, slope_l_2
        real(8) :: z_airfoil_u_1, z_airfoil_l_1, z_airfoil_u_2, z_airfoil_l_2
        real(8) :: spar_1_up, spar_1_low, foam_1_up, foam_1_low, spar_2_up, spar_2_low, foam_2_up, foam_2_low
        real(8) :: h_spar_1, h_foam_1, h_spar_2, h_foam_2, n_rib, m_airfoil, xc_airfoil
        real(8) :: z_cap_1_u, z_cap_1_l, z_cap_2_u, z_cap_2_l
        real(8) :: z_side_cap_1_u, z_side_cap_1_l, z_side_cap_2_u, z_side_cap_2_l
        real(8) :: z_reinf_u_1, z_reinf_l_1, z_reinf_u_2, z_reinf_l_2, z_sk_u_1, z_sk_l_1, z_sk_u_2, z_sk_l_2
        real(8) :: EAz, EAs, z_E, h1_u, h1_l, h2_u, h2_l
        real(8) :: I_cap_1_u, I_cap_1_l, I_cap_2_u, I_cap_2_l, I_spar_1, I_spar_2, I_skin, I_skin_reinf
        real(8) :: I_side_cap_1_u, I_side_cap_1_l, I_side_cap_2_u, I_side_cap_2_l
        real(8) :: EI_cap_1_u, EI_cap_1_l, EI_cap_2_u, EI_cap_2_l, EI, EA, t_sk_e
        real(8) :: sec(4, 230), x_N, EI_z, EI_xz, x_side_cap_1, x_side_cap_2, x_reinf_1, x_reinf_2
        real(8) :: xs(1000), Gt0(1000), t0(1000), Gt_s(1000), t_s(1000), Gt_add(1000), t_add(1000)
        real(8) :: Gt_u(100), Gt_l(100), dq_u(100), dq_l(100), z_q_u(100), z_q_l(100)
        real(8) :: A1, A2, A3, q_b1, q_b2, c_u(100), c_l(100), delta_1, delta_2, delta_3
        real(8) :: delta_1_2, delta_2_3, h_q_1, h_q_2, zt1, zt2, x_E, GJ, kGA, q0(4), qt(4)
        real(8) :: M3(3,3), Qb(3), Q(3), M4(4,4), U, S_shear
        real(8) :: I1_y, I2_y, I_cap_1_u_y, I_cap_1_l_y, I_cap_2_u_y, I_cap_2_l_y
        real(8) :: I_side_cap_1_y, I_side_cap_2_y, I_skin_y, I_skin_y_reinf
        real(8) :: x_rib, z_rib, d_rib_sq, Im, zc_airfoil, rhoI, F_shear, ws
        logical :: in_c1(1000), in_c2(1000), in_s1(1000), in_s2(1000), in_r(1000)
        integer :: k, j, c, nl, ns, index1, index2

        ! ---------- layer data of each component ----------
        do c = 1, NCOMP
            nl = nlay(c)
            call layer_arrays(nl, code(:, c), ang(:, c), coret(c), ud, core, E1(1:nl, c), E2(1:nl, c), &
                              G12(1:nl, c), nu(1:nl, c), th(1:nl, c), tl(1:nl, c), rho(1:nl, c))
            tc(c) = sum(tl(1:nl, c))
            rho_t(c) = sum(rho(1:nl, c) * tl(1:nl, c))
            rho_avg(c) = rho_t(c) / tc(c)
            call membrane(nl, E1(1:nl, c), E2(1:nl, c), G12(1:nl, c), nu(1:nl, c), th(1:nl, c), &
                          tl(1:nl, c), Ex(c), Ey(c), Gc(c), Slam(:, :, c))
        end do
        t_skin = tc(SKIN) / scale
        t_skin_reinf = tc(REINF) / scale
        t_spar_1 = tc(SPAR1) / scale
        t_spar_2 = tc(SPAR2) / scale
        t_cap_1_u = tc(CAP1U) / scale
        t_cap_1_l = tc(CAP1L) / scale
        t_cap_2_u = tc(CAP2U) / scale
        t_cap_2_l = tc(CAP2L) / scale
        t_side_cap_1 = tc(SIDE1) / scale
        t_side_cap_2 = tc(SIDE2) / scale
        t_rib = tc(RIB) / scale
        d_cap_1 = t_spar_1
        d_cap_2 = t_spar_2
        d_side_cap_1 = d_side_abs(1) / scale
        d_side_cap_2 = d_side_abs(2) / scale
        d_reinf_1 = d_reinf_abs(1) / scale
        d_reinf_2 = d_reinf_abs(2) / scale

        ! ---------- airfoil on the grid 0:.01:1 ----------
        do k = 1, 101
            xg(k) = 0.01d0 * (k - 1)
            call interp1(xup, zup, nup, xg(k), up(k))
            call interp1(xlo, zlo, nlo, xg(k), lp(k))
        end do
        do k = 1, 100
            eu(k) = sqrt((up(k+1) - up(k))**2 + 0.01d0**2)
            el(k) = sqrt((lp(k+1) - lp(k))**2 + 0.01d0**2)
            x_el(k) = 0.005d0 + 0.01d0 * (k - 1)
        end do

        ! ---------- spars ----------
        index1 = nint(x_spar_1 / 0.01d0)
        index2 = nint(x_spar_2 / 0.01d0)
        slope_u_1 = atan((up(index1 + 1) - up(index1)) / 0.01d0)
        slope_l_1 = atan((lp(index1 + 1) - lp(index1)) / 0.01d0)
        slope_u_2 = atan((up(index2 + 1) - up(index2)) / 0.01d0)
        slope_l_2 = atan((lp(index2 + 1) - lp(index2)) / 0.01d0)
        call interp1(xg, up, 101, x_spar_1, z_airfoil_u_1)
        call interp1(xg, lp, 101, x_spar_1, z_airfoil_l_1)
        call interp1(xg, up, 101, x_spar_2, z_airfoil_u_2)
        call interp1(xg, lp, 101, x_spar_2, z_airfoil_l_2)
        if (has_reinf == 1) then
            t_s_e = t_skin_reinf   ! skin thickness at the spars
        else
            t_s_e = t_skin
        end if
        spar_1_up = z_airfoil_u_1 - t_s_e / cos(slope_u_1)
        spar_1_low = z_airfoil_l_1 + t_s_e / cos(slope_l_1)
        foam_1_up = z_airfoil_u_1 - t_cap_1_u / cos(slope_u_1) - t_s_e / cos(slope_u_1)
        foam_1_low = z_airfoil_l_1 + t_cap_1_l / cos(slope_l_1) + t_s_e / cos(slope_l_1)
        spar_2_up = z_airfoil_u_2 - t_s_e / cos(slope_u_2)
        spar_2_low = z_airfoil_l_2 + t_s_e / cos(slope_l_2)
        foam_2_up = z_airfoil_u_2 - t_cap_2_u / cos(slope_u_2) - t_s_e / cos(slope_u_2)
        foam_2_low = z_airfoil_l_2 + t_cap_2_l / cos(slope_l_2) + t_s_e / cos(slope_l_2)
        h_spar_1 = spar_1_up - spar_1_low
        h_foam_1 = foam_1_up - foam_1_low
        h_spar_2 = spar_2_up - spar_2_low
        h_foam_2 = foam_2_up - foam_2_low

        ! ---------- mass per unit length (kg/m) and chordwise centre of mass ----------
        n_rib = 1.0d0 / (rib_spacing * scale)
        m_airfoil = (rho_t(SKIN) * (sum(eu) + sum(el)) + rho_t(SPAR1) * h_foam_1 + rho_t(SPAR2) * h_foam_2 &
            + rho_t(RIB) * (h_spar_1 + h_spar_2) / 2 * (x_spar_2 - x_spar_1) * scale * n_rib &
            + rho_t(CAP1U) * d_cap_1 + rho_t(CAP1L) * d_cap_1 + rho_t(CAP2U) * d_cap_2 + rho_t(CAP2L) * d_cap_2 &
            + rho_t(SIDE1) * d_side_cap_1 * 2 + rho_t(SIDE2) * d_side_cap_2 * 2) * scale
        if (has_reinf == 1) then
            m_airfoil = m_airfoil - rho_avg(SKIN) * t_skin * (2 * d_reinf_1 + 2 * d_reinf_2) * scale**2 &
                + rho_avg(REINF) * t_skin_reinf * (2 * d_reinf_1 + 2 * d_reinf_2) * scale**2
        end if
        xc_airfoil = rho_t(SKIN) * (sum(eu * x_el) + sum(el * x_el)) * scale / m_airfoil &
            + rho_t(SPAR1) * h_foam_1 * x_spar_1 * scale / m_airfoil &
            + rho_t(SPAR2) * h_foam_2 * x_spar_2 * scale / m_airfoil &
            + (rho_avg(RIB) * t_rib * (h_spar_1 + h_spar_2) / 2 * (x_spar_2 - x_spar_1) &
               * (x_spar_1 + x_spar_2) / 2 * scale * n_rib) * scale**2 / m_airfoil &
            + (rho_avg(CAP1U) * t_cap_1_u * d_cap_1 * x_spar_1) * scale**2 / m_airfoil &
            + (rho_avg(CAP1L) * t_cap_1_l * d_cap_1 * x_spar_1) * scale**2 / m_airfoil &
            + (rho_avg(CAP2U) * t_cap_2_u * d_cap_2 * x_spar_2) * scale**2 / m_airfoil &
            + (rho_avg(CAP2L) * t_cap_2_l * d_cap_2 * x_spar_2) * scale**2 / m_airfoil &
            + (rho_t(SIDE1) / scale * d_side_cap_1 * 2 * x_spar_1 &
               + rho_t(SIDE2) / scale * d_side_cap_2 * 2 * x_spar_2) * scale**2 / m_airfoil
        if (has_reinf == 1) then
            xc_airfoil = xc_airfoil - rho_t(SKIN) * (2 * d_reinf_1 * x_spar_1 + 2 * d_reinf_2 * x_spar_2) &
                * scale / m_airfoil + rho_t(REINF) * (2 * d_reinf_1 * x_spar_1 + 2 * d_reinf_2 * x_spar_2) &
                * scale / m_airfoil
        end if

        ! ---------- neutral axis z_E (Ex-weighted centroid of the whole section) ----------
        z_cap_1_u = spar_1_up - t_cap_1_u / 2 / cos(slope_u_1)
        z_cap_1_l = spar_1_low + t_cap_1_l / 2 / cos(slope_l_1)
        z_cap_2_u = spar_2_up - t_cap_2_u / 2 / cos(slope_u_2)
        z_cap_2_l = spar_2_low + t_cap_2_l / 2 / cos(slope_l_2)
        do k = 1, 100
            z_skin_u(k) = (up(k+1) + up(k)) / 2 - t_skin / 2 * eu(k) / 0.01d0
            z_skin_l(k) = (lp(k+1) + lp(k)) / 2 + t_skin / 2 * el(k) / 0.01d0
        end do
        z_side_cap_1_u = spar_1_up - t_side_cap_1 / 2 / cos(slope_u_1)
        z_side_cap_1_l = spar_1_low + t_side_cap_1 / 2 / cos(slope_l_1)
        z_side_cap_2_u = spar_2_up - t_side_cap_2 / 2 / cos(slope_u_2)
        z_side_cap_2_l = spar_2_low + t_side_cap_2 / 2 / cos(slope_l_2)
        EAz = (z_cap_1_u * Ex(CAP1U) * t_cap_1_u + z_cap_1_l * Ex(CAP1L) * t_cap_1_l) * d_cap_1 &
            + (z_cap_2_u * Ex(CAP2U) * t_cap_2_u + z_cap_2_l * Ex(CAP2L) * t_cap_2_l) * d_cap_2 &
            + Ex(SPAR1) * t_spar_1 * h_foam_1 * (foam_1_low + h_foam_1 / 2) &
            + Ex(SPAR2) * t_spar_2 * h_foam_2 * (foam_2_low + h_foam_2 / 2) &
            + Ex(SIDE1) * t_side_cap_1 * d_side_cap_1 * (z_side_cap_1_u + z_side_cap_1_l) &
            + Ex(SIDE2) * t_side_cap_2 * d_side_cap_2 * (z_side_cap_2_u + z_side_cap_2_l) &
            + Ex(SKIN) * t_skin * (sum(eu * z_skin_u) + sum(el * z_skin_l))
        EAs = (Ex(CAP1U) * t_cap_1_u + Ex(CAP1L) * t_cap_1_l) * d_cap_1 &
            + (Ex(CAP2U) * t_cap_2_u + Ex(CAP2L) * t_cap_2_l) * d_cap_2 &
            + Ex(SPAR1) * t_spar_1 * h_foam_1 + Ex(SPAR2) * t_spar_2 * h_foam_2 &
            + 2 * Ex(SIDE1) * t_side_cap_1 * d_side_cap_1 + 2 * Ex(SIDE2) * t_side_cap_2 * d_side_cap_2 &
            + Ex(SKIN) * t_skin * (sum(eu) + sum(el))
        z_reinf_u_1 = 0; z_reinf_l_1 = 0; z_reinf_u_2 = 0; z_reinf_l_2 = 0
        z_sk_u_1 = 0; z_sk_l_1 = 0; z_sk_u_2 = 0; z_sk_l_2 = 0
        if (has_reinf == 1) then
            z_reinf_u_1 = z_airfoil_u_1 - t_skin_reinf / 2 / cos(slope_u_1)
            z_reinf_l_1 = z_airfoil_l_1 + t_skin_reinf / 2 / cos(slope_l_1)
            z_reinf_u_2 = z_airfoil_u_2 - t_skin_reinf / 2 / cos(slope_u_2)
            z_reinf_l_2 = z_airfoil_l_2 + t_skin_reinf / 2 / cos(slope_l_2)
            z_sk_u_1 = z_airfoil_u_1 - t_skin / 2 / cos(slope_u_1)
            z_sk_l_1 = z_airfoil_l_1 + t_skin / 2 / cos(slope_l_1)
            z_sk_u_2 = z_airfoil_u_2 - t_skin / 2 / cos(slope_u_2)
            z_sk_l_2 = z_airfoil_l_2 + t_skin / 2 / cos(slope_l_2)
            EAz = EAz + d_reinf_1 * (Ex(REINF) * t_skin_reinf * (z_reinf_u_1 + z_reinf_l_1) &
                                     - Ex(SKIN) * t_skin * (z_sk_u_1 + z_sk_l_1)) &
                      + d_reinf_2 * (Ex(REINF) * t_skin_reinf * (z_reinf_u_2 + z_reinf_l_2) &
                                     - Ex(SKIN) * t_skin * (z_sk_u_2 + z_sk_l_2))
            EAs = EAs + 2 * d_reinf_1 * (Ex(REINF) * t_skin_reinf - Ex(SKIN) * t_skin) &
                      + 2 * d_reinf_2 * (Ex(REINF) * t_skin_reinf - Ex(SKIN) * t_skin)
        end if
        z_E = EAz / EAs

        ! ---------- second moments of area ----------
        h1_u = z_cap_1_u - z_E
        h1_l = z_E - z_cap_1_l
        h2_u = z_cap_2_u - z_E
        h2_l = z_E - z_cap_2_l
        I_cap_1_u = t_cap_1_u * d_cap_1 * h1_u**2
        I_cap_1_l = t_cap_1_l * d_cap_1 * h1_l**2
        I_cap_2_u = t_cap_2_u * d_cap_2 * h2_u**2
        I_cap_2_l = t_cap_2_l * d_cap_2 * h2_l**2
        I_spar_1 = t_spar_1 * h_foam_1**3 / 12 + t_spar_1 * h_foam_1 * (foam_1_up - h_foam_1 / 2 - z_E)**2
        I_spar_2 = t_spar_2 * h_foam_2**3 / 12 + t_spar_2 * h_foam_2 * (foam_2_up - h_foam_2 / 2 - z_E)**2
        I_skin = sum((eu * t_skin) * (z_skin_u - z_E)**2) + sum((el * t_skin) * (z_skin_l - z_E)**2)
        I_skin_reinf = 0
        if (has_reinf == 1) then
            I_skin = I_skin - t_skin * (d_reinf_1 * ((z_sk_u_1 - z_E)**2 + (z_sk_l_1 - z_E)**2) &
                                      + d_reinf_2 * ((z_sk_u_2 - z_E)**2 + (z_sk_l_2 - z_E)**2))
            I_skin_reinf = t_skin_reinf * (d_reinf_1 * ((z_reinf_u_1 - z_E)**2 + (z_reinf_l_1 - z_E)**2) &
                                         + d_reinf_2 * ((z_reinf_u_2 - z_E)**2 + (z_reinf_l_2 - z_E)**2))
        end if
        I_side_cap_1_u = t_side_cap_1 * d_side_cap_1 * (z_side_cap_1_u - z_E)**2
        I_side_cap_1_l = t_side_cap_1 * d_side_cap_1 * (z_side_cap_1_l - z_E)**2
        I_side_cap_2_u = t_side_cap_2 * d_side_cap_2 * (z_side_cap_2_u - z_E)**2
        I_side_cap_2_l = t_side_cap_2 * d_side_cap_2 * (z_side_cap_2_l - z_E)**2

        ! spar caps: bending stiffness from the D matrix of the cap laminate, offset from the neutral axis
        nl = nlay(CAP1U)
        EI_cap_1_u = cap_EI(nl, E1(1:nl,CAP1U), E2(1:nl,CAP1U), G12(1:nl,CAP1U), nu(1:nl,CAP1U), &
            th(1:nl,CAP1U), tl(1:nl,CAP1U), &
            (z_airfoil_u_1 - z_E - (t_s_e + t_cap_1_u / 2) / cos(slope_u_1)) * scale, d_cap_1 * scale)
        nl = nlay(CAP1L)
        EI_cap_1_l = cap_EI(nl, E1(1:nl,CAP1L), E2(1:nl,CAP1L), G12(1:nl,CAP1L), nu(1:nl,CAP1L), &
            th(1:nl,CAP1L), tl(1:nl,CAP1L), &
            (z_E - z_airfoil_l_1 - (t_s_e + t_cap_1_l / 2) / cos(slope_l_1)) * scale, d_cap_1 * scale)
        nl = nlay(CAP2U)
        EI_cap_2_u = cap_EI(nl, E1(1:nl,CAP2U), E2(1:nl,CAP2U), G12(1:nl,CAP2U), nu(1:nl,CAP2U), &
            th(1:nl,CAP2U), tl(1:nl,CAP2U), &
            (z_airfoil_u_2 - z_E - (t_s_e + t_cap_2_u / 2) / cos(slope_u_2)) * scale, d_cap_2 * scale)
        nl = nlay(CAP2L)
        EI_cap_2_l = cap_EI(nl, E1(1:nl,CAP2L), E2(1:nl,CAP2L), G12(1:nl,CAP2L), nu(1:nl,CAP2L), &
            th(1:nl,CAP2L), tl(1:nl,CAP2L), &
            (z_E - z_airfoil_l_2 - (t_s_e + t_cap_2_l / 2) / cos(slope_l_2)) * scale, d_cap_2 * scale)

        EI = (Ex(SPAR1) * I_spar_1 + EI_cap_1_u / scale**4 + EI_cap_1_l / scale**4 &
              + Ex(SIDE1) * (I_side_cap_1_u + I_side_cap_1_l) &
              + Ex(SPAR2) * I_spar_2 + EI_cap_2_u / scale**4 + EI_cap_2_l / scale**4 &
              + Ex(SIDE2) * (I_side_cap_2_u + I_side_cap_2_l) + Ex(SKIN) * I_skin) * scale**4
        if (has_reinf == 1) EI = EI + Ex(REINF) * I_skin_reinf * scale**4

        EA = (Ex(SPAR1) * t_spar_1 * h_foam_1 + Ex(SPAR2) * t_spar_2 * h_foam_2 &
              + Ex(CAP1U) * t_cap_1_u * d_cap_1 + Ex(CAP1L) * t_cap_1_l * d_cap_1 &
              + Ex(CAP2U) * t_cap_2_u * d_cap_2 + Ex(CAP2L) * t_cap_2_l * d_cap_2 &
              + Ex(SIDE1) * t_side_cap_1 * d_side_cap_1 * 2 + Ex(SIDE2) * t_side_cap_2 * d_side_cap_2 * 2 &
              + Ex(SKIN) * t_skin * (sum(eu) + sum(el))) * scale**2
        if (has_reinf == 1) EA = EA + (Ex(REINF) * t_skin_reinf - Ex(SKIN) * t_skin) &
                                  * (2 * d_reinf_1 + 2 * d_reinf_2) * scale**2

        ! ---------- in-plane (chordwise) bending: rows [Ex*A, x, z, own Ex*I] ----------
        x_side_cap_1 = x_spar_1 + d_cap_1 / 2 + d_side_cap_1 / 2
        x_side_cap_2 = x_spar_2 - d_cap_2 / 2 - d_side_cap_2 / 2
        ns = 0
        call add_row(Ex(CAP1U) * t_cap_1_u * d_cap_1, x_spar_1, z_cap_1_u, Ex(CAP1U) * t_cap_1_u * d_cap_1**3 / 12)
        call add_row(Ex(CAP1L) * t_cap_1_l * d_cap_1, x_spar_1, z_cap_1_l, Ex(CAP1L) * t_cap_1_l * d_cap_1**3 / 12)
        call add_row(Ex(CAP2U) * t_cap_2_u * d_cap_2, x_spar_2, z_cap_2_u, Ex(CAP2U) * t_cap_2_u * d_cap_2**3 / 12)
        call add_row(Ex(CAP2L) * t_cap_2_l * d_cap_2, x_spar_2, z_cap_2_l, Ex(CAP2L) * t_cap_2_l * d_cap_2**3 / 12)
        call add_row(Ex(SPAR1) * t_spar_1 * h_foam_1, x_spar_1, foam_1_low + h_foam_1 / 2, &
                     Ex(SPAR1) * h_foam_1 * t_spar_1**3 / 12)
        call add_row(Ex(SPAR2) * t_spar_2 * h_foam_2, x_spar_2, foam_2_low + h_foam_2 / 2, &
                     Ex(SPAR2) * h_foam_2 * t_spar_2**3 / 12)
        ws = Ex(SIDE1) * t_side_cap_1 * d_side_cap_1
        call add_row(ws, x_side_cap_1, z_side_cap_1_u, ws * d_side_cap_1**2 / 12)
        call add_row(ws, x_side_cap_1, z_side_cap_1_l, ws * d_side_cap_1**2 / 12)
        ws = Ex(SIDE2) * t_side_cap_2 * d_side_cap_2
        call add_row(ws, x_side_cap_2, z_side_cap_2_u, ws * d_side_cap_2**2 / 12)
        call add_row(ws, x_side_cap_2, z_side_cap_2_l, ws * d_side_cap_2**2 / 12)
        do k = 1, 100
            call add_row(Ex(SKIN) * t_skin * eu(k), x_el(k), z_skin_u(k), 0.0d0)
        end do
        do k = 1, 100
            call add_row(Ex(SKIN) * t_skin * el(k), x_el(k), z_skin_l(k), 0.0d0)
        end do
        x_reinf_1 = 0; x_reinf_2 = 0
        if (has_reinf == 1) then
            x_reinf_1 = x_spar_1 + d_side_cap_1 / 2
            x_reinf_2 = x_spar_2 - d_side_cap_2 / 2
            ws = Ex(REINF) * t_skin_reinf
            call add_row(ws * d_reinf_1, x_reinf_1, z_reinf_u_1, ws * d_reinf_1**3 / 12)
            call add_row(ws * d_reinf_1, x_reinf_1, z_reinf_l_1, ws * d_reinf_1**3 / 12)
            call add_row(ws * d_reinf_2, x_reinf_2, z_reinf_u_2, ws * d_reinf_2**3 / 12)
            call add_row(ws * d_reinf_2, x_reinf_2, z_reinf_l_2, ws * d_reinf_2**3 / 12)
            ws = Ex(SKIN) * t_skin
            call add_row(-ws * d_reinf_1, x_reinf_1, z_sk_u_1, -ws * d_reinf_1**3 / 12)
            call add_row(-ws * d_reinf_1, x_reinf_1, z_sk_l_1, -ws * d_reinf_1**3 / 12)
            call add_row(-ws * d_reinf_2, x_reinf_2, z_sk_u_2, -ws * d_reinf_2**3 / 12)
            call add_row(-ws * d_reinf_2, x_reinf_2, z_sk_l_2, -ws * d_reinf_2**3 / 12)
        end if
        x_N = sum(sec(1, 1:ns) * sec(2, 1:ns)) / sum(sec(1, 1:ns))
        EI_z = sum(sec(1, 1:ns) * (sec(2, 1:ns) - x_N)**2 + sec(4, 1:ns)) * scale**4
        EI_xz = -sum(sec(1, 1:ns) * (sec(2, 1:ns) - x_N) * (sec(3, 1:ns) - z_E)) * scale**4

        ! ---------- shear flow path, cell areas ----------
        do j = 1, 1000
            xs(j) = 0.0005d0 + 0.001d0 * (j - 1)
        end do
        Gt0 = Gc(SKIN) * t_skin
        t0 = t_skin
        if (has_reinf == 1) then
            in_r = (xs > x_reinf_1 - d_reinf_1 / 2 .and. xs < x_reinf_1 + d_reinf_1 / 2) .or. &
                   (xs > x_reinf_2 - d_reinf_2 / 2 .and. xs < x_reinf_2 + d_reinf_2 / 2)
            where (in_r)
                Gt0 = Gc(REINF) * t_skin_reinf
                t0 = t_skin_reinf
            end where
        end if
        in_c1 = xs > x_spar_1 - d_cap_1 / 2 .and. xs < x_spar_1 + d_cap_1 / 2
        in_c2 = xs > x_spar_2 - d_cap_2 / 2 .and. xs < x_spar_2 + d_cap_2 / 2
        in_s1 = xs > x_spar_1 + d_cap_1 / 2 .and. xs < x_spar_1 + d_cap_1 / 2 + d_side_cap_1
        in_s2 = xs > x_spar_2 - d_cap_2 / 2 - d_side_cap_2 .and. xs < x_spar_2 - d_cap_2 / 2
        Gt_s = Gc(SIDE1) * t_side_cap_1 * merge(1d0, 0d0, in_s1) + Gc(SIDE2) * t_side_cap_2 * merge(1d0, 0d0, in_s2)
        t_s = t_side_cap_1 * merge(1d0, 0d0, in_s1) + t_side_cap_2 * merge(1d0, 0d0, in_s2)
        ! upper surface
        Gt_add = Gt_s + Gc(CAP1U) * t_cap_1_u * merge(1d0, 0d0, in_c1) + Gc(CAP2U) * t_cap_2_u * merge(1d0, 0d0, in_c2)
        t_add = t_s + t_cap_1_u * merge(1d0, 0d0, in_c1) + t_cap_2_u * merge(1d0, 0d0, in_c2)
        do k = 1, 100
            Gt_u(k) = 1.0d0 / (sum(1.0d0 / (Gt0(10*k-9:10*k) + Gt_add(10*k-9:10*k))) / 10)
            dq_u(k) = sum((Gt0(10*k-9:10*k) * t0(10*k-9:10*k) / 2 + Gt_add(10*k-9:10*k) &
                      * (t0(10*k-9:10*k) + t_add(10*k-9:10*k) / 2)) / (Gt0(10*k-9:10*k) + Gt_add(10*k-9:10*k))) / 10
        end do
        ! lower surface
        Gt_add = Gt_s + Gc(CAP1L) * t_cap_1_l * merge(1d0, 0d0, in_c1) + Gc(CAP2L) * t_cap_2_l * merge(1d0, 0d0, in_c2)
        t_add = t_s + t_cap_1_l * merge(1d0, 0d0, in_c1) + t_cap_2_l * merge(1d0, 0d0, in_c2)
        do k = 1, 100
            Gt_l(k) = 1.0d0 / (sum(1.0d0 / (Gt0(10*k-9:10*k) + Gt_add(10*k-9:10*k))) / 10)
            dq_l(k) = sum((Gt0(10*k-9:10*k) * t0(10*k-9:10*k) / 2 + Gt_add(10*k-9:10*k) &
                      * (t0(10*k-9:10*k) + t_add(10*k-9:10*k) / 2)) / (Gt0(10*k-9:10*k) + Gt_add(10*k-9:10*k))) / 10
        end do
        do k = 1, 100
            z_q_u(k) = (up(k+1) + up(k)) / 2 - dq_u(k) * eu(k) / 0.01d0
            z_q_l(k) = (lp(k+1) + lp(k)) / 2 + dq_l(k) * el(k) / 0.01d0
        end do
        A1 = sum((z_q_u(1:index1-1) - z_q_l(1:index1-1)) * 0.01d0)
        A2 = sum((z_q_u(index1:index2-1) - z_q_l(index1:index2-1)) * 0.01d0)
        A3 = sum((z_q_u(index2:100) - z_q_l(index2:100)) * 0.01d0)

        ! ---------- open-section shear flow in the spar webs for a unit shear force ----------
        F_shear = 1.0d0
        t_sk_e = Ex(SKIN) * t_skin / 6
        q_b1 = F_shear / EI * ((Ex(CAP1U) + Ex(CAP1L)) / 2 * d_cap_1 * (t_cap_1_u + t_cap_1_l) / 2 &
            + Ex(SIDE1) * d_side_cap_1 * t_side_cap_1 + Ex(SPAR1) * h_spar_1 * t_spar_1 / 6 * (2 - 1) &
            + (sum(eu(index1:index2-1)) + sum(el(index1:index2-1))) / 2 * t_sk_e * (2 + 1) &
            + (sum(eu(1:index1-1)) + sum(el(1:index1-1))) / 2 * t_sk_e * (2 + 0)) * h_spar_1 / 2 * scale**3
        q_b2 = F_shear / EI * ((Ex(CAP2U) + Ex(CAP2L)) / 2 * d_cap_2 * (t_cap_2_u + t_cap_2_l) / 2 &
            + Ex(SIDE2) * d_side_cap_2 * t_side_cap_2 + Ex(SPAR2) * h_spar_2 * t_spar_2 / 6 * (2 - 1) &
            + (sum(eu(index1:index2-1)) + sum(el(index1:index2-1))) / 2 * t_sk_e * (2 + 1) &
            + (sum(eu(index2:100)) + sum(el(index2:100))) / 2 * t_sk_e * (2 + 0)) * h_spar_2 / 2 * scale**3
        if (has_reinf == 1) then
            q_b1 = q_b1 + F_shear / EI * Ex(REINF) * t_skin_reinf * d_reinf_1 * h_spar_1 / 2 * scale**3
            q_b2 = q_b2 + F_shear / EI * Ex(REINF) * t_skin_reinf * d_reinf_2 * h_spar_2 / 2 * scale**3
        end if

        ! integral of ds/(G t) of each wall
        c_u = eu / Gt_u
        c_l = el / Gt_l
        delta_1 = sum(c_u(1:index1-1)) + sum(c_l(1:index1-1))
        delta_2 = sum(c_u(index1:index2-1)) + sum(c_l(index1:index2-1))
        delta_3 = sum(c_u(index2:100)) + sum(c_l(index2:100))
        call interp1(x_el, z_q_u, 100, x_spar_1, zt1)
        call interp1(x_el, z_q_l, 100, x_spar_1, zt2)
        h_q_1 = zt1 - zt2
        call interp1(x_el, z_q_u, 100, x_spar_2, zt1)
        call interp1(x_el, z_q_l, 100, x_spar_2, zt2)
        h_q_2 = zt1 - zt2
        delta_1_2 = h_q_1 / Gc(SPAR1) / t_spar_1
        delta_2_3 = h_q_2 / Gc(SPAR2) / t_spar_2

        ! ---------- shear centre (shear_center.m) ----------
        M3 = reshape([delta_1 + delta_1_2, -delta_1_2, 0.0d0, &
                      -delta_1_2, delta_2 + delta_1_2 + delta_2_3, -delta_2_3, &
                      0.0d0, -delta_2_3, delta_3 + delta_2_3], [3, 3])
        Qb = [-q_b1 * delta_1_2, q_b1 * delta_1_2 - q_b2 * delta_2_3, q_b2 * delta_2_3]
        call solve(3, M3, Qb, Q)
        x_E = (2 * (A1 * Q(1) + A2 * Q(2) + A3 * Q(3)) + q_b2 * h_spar_2 * x_spar_2 + q_b1 * h_spar_1 * x_spar_1) &
              / (q_b1 * h_spar_1 + q_b2 * h_spar_2)

        ! ---------- torsional stiffness (shear_flow.m) for a unit torque ----------
        M4 = 0.0d0
        M4(1,:) = [(delta_1 + delta_1_2) / 2 / (A1 * scale**2), -delta_1_2 / 2 / (A1 * scale**2), 0.0d0, -1.0d0]
        M4(2,:) = [-delta_1_2 / 2 / (A2 * scale**2), (delta_2 + delta_1_2 + delta_2_3) / 2 / (A2 * scale**2), &
                   -delta_2_3 / 2 / (A2 * scale**2), -1.0d0]
        M4(3,:) = [0.0d0, -delta_2_3 / 2 / (A3 * scale**2), (delta_3 + delta_2_3) / 2 / (A3 * scale**2), -1.0d0]
        M4(4,:) = [2 * A1 * scale**2, 2 * A2 * scale**2, 2 * A3 * scale**2, 0.0d0]
        call solve(4, M4, [0.0d0, 0.0d0, 0.0d0, 1.0d0], q0)
        GJ = 1.0d0 / q0(4)
        qt = q0

        ! ---------- transverse shear stiffness kappa*G*A (shear_stiffness.m) ----------
        U = Q(1)**2 * delta_1 + Q(2)**2 * delta_2 + Q(3)**2 * delta_3 &
            + (Q(1) - Q(2) + q_b1)**2 * delta_1_2 + (Q(2) - Q(3) + q_b2)**2 * delta_2_3
        S_shear = (q_b1 * h_spar_1 + q_b2 * h_spar_2) * scale
        if (U <= 0 .or. S_shear == 0) then
            kGA = huge(1.0d0)
        else
            kGA = S_shear**2 / U
        end if

        ! ---------- mass moment of inertia about the elastic axis ----------
        I1_y = t_spar_1 * h_foam_1 * (x_E - x_spar_1)**2
        I2_y = t_spar_2 * h_foam_2 * (x_E - x_spar_2)**2
        I_cap_1_u_y = t_cap_1_u * d_cap_1 * (x_E - x_spar_1)**2
        I_cap_1_l_y = t_cap_1_l * d_cap_1 * (x_E - x_spar_1)**2
        I_cap_2_u_y = t_cap_2_u * d_cap_2 * (x_E - x_spar_2)**2
        I_cap_2_l_y = t_cap_2_l * d_cap_2 * (x_E - x_spar_2)**2
        I_side_cap_1_y = 2 * t_side_cap_1 * d_side_cap_1 * (x_E - x_spar_1)**2
        I_side_cap_2_y = 2 * t_side_cap_2 * d_side_cap_2 * (x_E - x_spar_2)**2
        I_skin_y = sum((eu * t_skin) * (x_el - x_E)**2) + sum((el * t_skin) * (x_el - x_E)**2)
        I_skin_y_reinf = 0
        if (has_reinf == 1) then
            I_skin_y = I_skin_y - 2 * (x_spar_1 - x_E)**2 * d_reinf_1 * t_skin - 2 * (x_spar_2 - x_E)**2 * d_reinf_2 * t_skin
            I_skin_y_reinf = 2 * (x_spar_1 - x_E)**2 * d_reinf_1 * t_skin_reinf &
                           + 2 * (x_spar_2 - x_E)**2 * d_reinf_2 * t_skin_reinf
        end if
        x_rib = (x_spar_1 + x_spar_2) / 2
        z_rib = (spar_1_up + spar_1_low + spar_2_up + spar_2_low) / 4
        d_rib_sq = (x_rib - x_E)**2 + (z_rib - z_E)**2
        Im = ((I_spar_1 + I1_y) * rho_avg(SPAR1) + (I_spar_2 + I2_y) * rho_avg(SPAR2) &
              + (I_cap_1_u + I_cap_1_u_y) * rho_avg(CAP1U) + (I_cap_1_l + I_cap_1_l_y) * rho_avg(CAP1L) &
              + (I_cap_2_u + I_cap_2_u_y) * rho_avg(CAP2U) + (I_cap_2_l + I_cap_2_l_y) * rho_avg(CAP2L) &
              + (I_side_cap_1_u + I_side_cap_1_l + I_side_cap_1_y) * rho_avg(SIDE1) &
              + (I_side_cap_2_u + I_side_cap_2_l + I_side_cap_2_y) * rho_avg(SIDE2) &
              + (I_skin + I_skin_y) * rho_avg(SKIN)) * scale**4 &
             + rho_avg(RIB) * t_rib * (h_spar_1 + h_spar_2) / 2 * (x_spar_2 - x_spar_1) &
               * (((h_spar_1 + h_spar_2)**2 / 4 + (x_spar_2 - x_spar_1)**2) / 12 + d_rib_sq) * n_rib * scale**5
        if (has_reinf == 1) Im = Im + (I_skin_reinf + I_skin_y_reinf) * rho_avg(REINF) * scale**4

        ! ---------- vertical centre of mass ----------
        zc_airfoil = (rho_t(SKIN) * (sum(eu * z_skin_u) + sum(el * z_skin_l)) &
            + rho_t(SPAR1) * h_foam_1 * (foam_1_low + h_foam_1 / 2) + rho_t(SPAR2) * h_foam_2 * (foam_2_low + h_foam_2 / 2) &
            + rho_t(RIB) * (h_spar_1 + h_spar_2) / 2 * (x_spar_2 - x_spar_1) * scale * n_rib * z_rib &
            + rho_t(CAP1U) * d_cap_1 * z_cap_1_u + rho_t(CAP1L) * d_cap_1 * z_cap_1_l &
            + rho_t(CAP2U) * d_cap_2 * z_cap_2_u + rho_t(CAP2L) * d_cap_2 * z_cap_2_l &
            + rho_t(SIDE1) * d_side_cap_1 * (z_side_cap_1_u + z_side_cap_1_l) &
            + rho_t(SIDE2) * d_side_cap_2 * (z_side_cap_2_u + z_side_cap_2_l)) * scale / m_airfoil
        if (has_reinf == 1) then
            zc_airfoil = zc_airfoil + (rho_t(REINF) * (d_reinf_1 * (z_reinf_u_1 + z_reinf_l_1) &
                + d_reinf_2 * (z_reinf_u_2 + z_reinf_l_2)) - rho_t(SKIN) * (d_reinf_1 * (z_sk_u_1 + z_sk_l_1) &
                + d_reinf_2 * (z_sk_u_2 + z_sk_l_2))) * scale / m_airfoil
        end if

        ! ---------- rotary inertia about the bending axis (for Timoshenko) ----------
        rhoI = (I_spar_1 * rho_avg(SPAR1) + I_spar_2 * rho_avg(SPAR2) &
                + I_cap_1_u * rho_avg(CAP1U) + I_cap_1_l * rho_avg(CAP1L) &
                + I_cap_2_u * rho_avg(CAP2U) + I_cap_2_l * rho_avg(CAP2L) &
                + (I_side_cap_1_u + I_side_cap_1_l) * rho_avg(SIDE1) &
                + (I_side_cap_2_u + I_side_cap_2_l) * rho_avg(SIDE2) + I_skin * rho_avg(SKIN)) * scale**4 &
               + rho_avg(RIB) * t_rib * (h_spar_1 + h_spar_2) / 2 * (x_spar_2 - x_spar_1) &
                 * ((h_spar_1 + h_spar_2)**2 / 48 + (z_rib - z_E)**2) * n_rib * scale**5
        if (has_reinf == 1) rhoI = rhoI + I_skin_reinf * rho_avg(REINF) * scale**4


        ! =====================================================================================
        ! Stresses and failure (mode >= 1) - "Mean stress" ... "von Mises" parts of
        ! cross_section_analysis_CW.m, with the real loads of this station
        ! =====================================================================================
        sout = 0.0d0
        if (mode >= 1) then
            Mb = ldat(1); Fs = ldat(2); Mt = ldat(3); Fnet = ldat(4)
            kappa = -Mb / EI
            sig_u_skin = kappa * Ex(SKIN) * maxval(up - z_E) * scale
            sig_l_skin = kappa * Ex(SKIN) * minval(lp - z_E) * scale
            sig_u_sr = 0; sig_l_sr = 0
            if (has_reinf == 1) then
                sig_u_sr = kappa * Ex(REINF) * max(z_airfoil_u_1 - z_E, z_airfoil_u_2 - z_E) * scale
                sig_l_sr = kappa * Ex(REINF) * min(z_airfoil_l_1 - z_E, z_airfoil_l_2 - z_E) * scale
            end if
            sig_u_s1 = kappa * Ex(SPAR1) * (spar_1_up - z_E) * scale
            sig_l_s1 = kappa * Ex(SPAR1) * (spar_1_low - z_E) * scale
            sig_u_s2 = kappa * Ex(SPAR2) * (spar_2_up - z_E) * scale
            sig_l_s2 = kappa * Ex(SPAR2) * (spar_2_low - z_E) * scale
            sig_c1u = kappa * Ex(CAP1U) * (z_airfoil_u_1 - z_E - t_s_e / cos(slope_u_1)) * scale
            sig_c1l = kappa * Ex(CAP1L) * (z_airfoil_l_1 - z_E + t_s_e / cos(slope_l_1)) * scale
            sig_c2u = kappa * Ex(CAP2U) * (z_airfoil_u_2 - z_E - t_s_e / cos(slope_u_2)) * scale
            sig_c2l = kappa * Ex(CAP2L) * (z_airfoil_l_2 - z_E + t_s_e / cos(slope_l_2)) * scale
            sig_us1 = kappa * Ex(SIDE1) * (spar_1_up - z_E) * scale
            sig_ls1 = kappa * Ex(SIDE1) * (spar_1_low - z_E) * scale
            sig_us2 = kappa * Ex(SIDE2) * (spar_2_up - z_E) * scale
            sig_ls2 = kappa * Ex(SIDE2) * (spar_2_low - z_E) * scale

            ! additional load due to taper (Megson 23.6)
            dF = 0; dMt = 0
            if (ldat(5) > 0.5d0) then
                cn = ldat(6)
                ! Slope of the cap lines from the taper of the wing only: the airfoil surface at the
                ! spar scales with the chord, the skin thickness under the cap is the same at both
                ! stations. (cross_section_analysis_CW.m took the difference of the cap positions of the
                ! two stations; where the layup changes between zones the cap position jumps by the
                ! change of skin thickness, e.g. 9 mm at y = 3.75 m, which gave a false slope and a
                ! spurious shear-force peak at the last station of the zone.)
                ! Inside a zone both forms are identical; ldat(8:11) are no longer needed.
                dzu1 = z_airfoil_u_1 * (scale - cn) / ldat(13)
                dzl1 = z_airfoil_l_1 * (scale - cn) / ldat(13)
                dzu2 = z_airfoil_u_2 * (scale - cn) / ldat(13)
                dzl2 = z_airfoil_l_2 * (scale - cn) / ldat(13)
                dx1 = (-ldat(7) + x_spar_1 * cn + ldat(12) - x_spar_1 * scale) / ldat(13)
                dx2 = (-ldat(7) + x_spar_2 * cn + ldat(12) - x_spar_2 * scale) / ldat(13)
                dF = (-(sig_c1u * d_cap_1 * t_cap_1_u + sig_us1 * d_side_cap_1 * t_side_cap_1) * dzu1 &
                      - (sig_c1l * d_cap_1 * t_cap_1_l + sig_ls1 * d_side_cap_1 * t_side_cap_1) * dzl1 &
                      - (sig_c2u * d_cap_2 * t_cap_2_u + sig_us2 * d_side_cap_2 * t_side_cap_2) * dzu2 &
                      - (sig_c2l * d_cap_2 * t_cap_2_l + sig_ls2 * d_side_cap_2 * t_side_cap_2) * dzl2) * scale**2
                dMt = (-(sig_c1u * d_cap_1 * t_cap_1_u + sig_us1 * d_side_cap_1 * t_side_cap_1) * dx1 * (spar_1_up - z_E) &
                       - (sig_c1l * d_cap_1 * t_cap_1_l + sig_ls1 * d_side_cap_1 * t_side_cap_1) * dx1 * (spar_1_low - z_E) &
                       - (sig_c2u * d_cap_2 * t_cap_2_u + sig_us2 * d_side_cap_2 * t_side_cap_2) * dx2 * (spar_2_up - z_E) &
                       - (sig_c2l * d_cap_2 * t_cap_2_l + sig_ls2 * d_side_cap_2 * t_side_cap_2) * dx2 * (spar_2_low - z_E)) &
                      * scale**3
                if (has_reinf == 1) then
                    dF = dF - (sig_u_sr * t_skin_reinf * d_reinf_1 * dzu1 + sig_l_sr * t_skin_reinf * d_reinf_1 * dzl1 &
                             + sig_u_sr * t_skin_reinf * d_reinf_2 * dzu2 + sig_l_sr * t_skin_reinf * d_reinf_2 * dzl2) * scale**2
                    dMt = dMt - (sig_u_sr * t_skin_reinf * d_reinf_1 * dx1 * (spar_1_up - z_E) &
                               + sig_l_sr * t_skin_reinf * d_reinf_1 * dx1 * (spar_1_low - z_E) &
                               + sig_u_sr * t_skin_reinf * d_reinf_2 * dx2 * (spar_2_up - z_E) &
                               + sig_l_sr * t_skin_reinf * d_reinf_2 * dx2 * (spar_2_low - z_E)) * scale**3
                end if
            end if
            Fs = Fs + dF
            if (Fs == 0) Fs = 0.01d0
            Mt = Mt - dMt
            if (Mt == 0) Mt = 0.1d0

            ! closed-cell shear flows (shear_flow.m) with the real shear force and torque.
            ! Correction of shear_flow.m: the open-section flow terms of the three twist-rate
            ! equations are divided by 2*A_R like the closed-flow terms (Megson eq. 23.10):
            !   d(theta)/dz = 1/(2 A_R G) * [ sum of q_closed * delta + q_b * delta ]
            Qb4 = [-q_b1 * Fs * delta_1_2 / (2 * A1 * scale**2), &
                   (q_b1 * Fs * delta_1_2 - q_b2 * Fs * delta_2_3) / (2 * A2 * scale**2), &
                   q_b2 * Fs * delta_2_3 / (2 * A3 * scale**2), &
                   -q_b2 * Fs * h_spar_2 * scale * (x_spar_2 - x_E) * scale - q_b1 * Fs * h_spar_1 * scale &
                   * (x_spar_1 - x_E) * scale + Mt]
            call solve(4, M4, Qb4, q4)
            qq = q4(1:3) / (t_skin * scale)
            ii = maxloc(abs(qq), dim=1)
            tau_skin = qq(ii)
            tau_c1u = tau_skin * t_skin / t_cap_1_u
            tau_c1l = tau_skin * t_skin / t_cap_1_l
            tau_c2u = tau_skin * t_skin / t_cap_2_u
            tau_c2l = tau_skin * t_skin / t_cap_2_l
            tau_sr = 0
            if (has_reinf == 1) tau_sr = tau_skin * t_skin / t_skin_reinf
            tau_side1 = tau_skin * t_skin / t_side_cap_1
            tau_side2 = tau_skin * t_skin / t_side_cap_2
            tau_s1 = (q_b1 * Fs + q4(1) - q4(2)) / (t_spar_1 * scale)
            tau_s2 = (q_b2 * Fs + q4(2) - q4(3)) / (t_spar_2 * scale)

            ! rib and spar compression, rib shear
            Ez_s1 = Ey(SPAR1); Ez_s2 = Ey(SPAR2); Ez_rib = Ey(RIB)
            a_rib = rib_spacing * scale
            S_rib = (x_spar_2 - x_spar_1) * t_rib * scale**2
            if (ldat(5) > 0.5d0) then
                compr = Fnet / (S_rib * Ez_rib * n_rib + t_spar_1 * scale * Ez_s1 + t_spar_2 * scale * Ez_s2)
            else
                compr = 0
            end if
            rib_tau = a_rib * Fnet / 2 / (min(h_spar_1, h_spar_2) * t_rib * scale**2)

            ! Tsai-Hill of every check: (component, sigma_x, sigma_y, tau)
            chkc = [SKIN, SKIN, REINF, REINF, SPAR1, SPAR1, SPAR2, SPAR2, CAP1U, CAP1L, CAP2U, CAP2L, RIB, RIB, &
                    SIDE1, SIDE1, SIDE2, SIDE2]
            chk(:, 1) = [sig_u_skin, 0.0d0, tau_skin]
            chk(:, 2) = [sig_l_skin, 0.0d0, tau_skin]
            chk(:, 3) = [sig_u_sr, 0.0d0, tau_sr]
            chk(:, 4) = [sig_l_sr, 0.0d0, tau_sr]
            chk(:, 5) = [sig_u_s1, -compr * Ez_s1, tau_s1]
            chk(:, 6) = [sig_l_s1, -compr * Ez_s1, tau_s1]
            chk(:, 7) = [sig_u_s2, -compr * Ez_s2, tau_s2]
            chk(:, 8) = [sig_l_s2, -compr * Ez_s2, tau_s2]
            chk(:, 9) = [sig_c1u, 0.0d0, tau_c1u]
            chk(:, 10) = [sig_c1l, 0.0d0, tau_c1l]
            chk(:, 11) = [sig_c2u, 0.0d0, tau_c2u]
            chk(:, 12) = [sig_c2l, 0.0d0, tau_c2l]
            chk(:, 13) = [0.0d0, -compr * Ez_rib, rib_tau]
            chk(:, 14) = [0.0d0, -compr * Ez_rib, rib_tau]
            chk(:, 15) = [sig_us1, 0.0d0, tau_side1]
            chk(:, 16) = [sig_ls1, 0.0d0, tau_side1]
            chk(:, 17) = [sig_us2, 0.0d0, tau_side2]
            chk(:, 18) = [sig_ls2, 0.0d0, tau_side2]
            do ii = 1, NCHECK
                c = chkc(ii)
                if ((ii == 3 .or. ii == 4) .and. has_reinf /= 1) then
                    if (mode == 2) write(*,'(2I6)') ii, 0
                    cycle
                end if
                nl2 = nlay(c)
                strain = matmul(Slam(:, :, c), chk(:, ii))
                call tsai_hill_layers(nl2, code(:, c), E1(1:nl2, c), E2(1:nl2, c), G12(1:nl2, c), nu(1:nl2, c), &
                                      th(1:nl2, c), ud_str, core_str, strain, fl(1:nl2), sg(:, 1:nl2))
                sout(2 * ii - 1) = maxval(fl(1:nl2))
                sout(2 * ii) = maxloc(fl(1:nl2), dim=1)
                if (mode == 2) then
                    write(*,'(2I6)') ii, nl2
                    do j = 1, nl2
                        write(*,'(I3,5ES17.8)') code(j, c), th(j, c), sg(:, j), fl(j)
                    end do
                    write(*,'(6ES17.8)') chk(:, ii), strain
                end if
            end do

            ! buckling of the skin panel between ribs and of the rib web (Gibson eq. 7.147)
            j = 2 * NCHECK
            N_c = abs(min(sig_u_skin, sig_l_skin)) * t_skin * scale
            nl2 = nlay(SKIN)
            call plate_D(nl2, E1(1:nl2,SKIN), E2(1:nl2,SKIN), G12(1:nl2,SKIN), nu(1:nl2,SKIN), th(1:nl2,SKIN), &
                         tl(1:nl2,SKIN), Dm)
            if (N_c > 0) sout(j + 1) = 1.0d0 / buckling_ratio(Dm, a_rib, (x_spar_2 - x_spar_1) * scale, N_c, 20)
            N_c = compr * Ez_rib * t_rib * scale
            nl2 = nlay(RIB)
            call plate_D(nl2, E1(1:nl2,RIB), E2(1:nl2,RIB), G12(1:nl2,RIB), nu(1:nl2,RIB), th(1:nl2,RIB), &
                         tl(1:nl2,RIB), Dm)
            if (N_c > 0) sout(j + 2) = 1.0d0 / buckling_ratio(Dm, (h_spar_1 + h_spar_2) / 2 * scale, &
                                                             (x_spar_2 - x_spar_1) * scale, N_c, 10)
            ! von Mises (as the MATLAB code, for comparison)
            sout(j + 3) = von_mises(sig_u_skin, 0.0d0, tau_skin) * t_skin * scale / (t_skin * scale - coret(SKIN))
            sout(j + 4) = von_mises(sig_l_skin, 0.0d0, tau_skin) * t_skin * scale / (t_skin * scale - coret(SKIN))
            if (has_reinf == 1) then
                sout(j + 5) = von_mises(sig_u_sr, 0.0d0, tau_sr)
                sout(j + 6) = von_mises(sig_l_sr, 0.0d0, tau_sr)
            else
                sout(j + 5) = sout(j + 3)
                sout(j + 6) = sout(j + 4)
            end if
            sout(j + 7) = von_mises(sig_c1u, 0.0d0, tau_c1u)
            sout(j + 8) = von_mises(sig_c2u, 0.0d0, tau_c2u)
            sout(j + 9) = von_mises(sig_c1l, 0.0d0, tau_c1l)
            sout(j + 10) = von_mises(sig_c2l, 0.0d0, tau_c2l)
            sout(j + 11) = von_mises(0.0d0, -compr * Ez_rib, rib_tau)
            sout(j + 12) = sout(j + 11)
            sout(j + 13) = sig_u_skin
            sout(j + 14) = sig_l_skin
            sout(j + 15) = tau_skin
            sout(j + 16) = compr
            sout(j + 17) = Mb
            sout(j + 18) = Fs
            sout(j + 19) = Mt
        end if

        ! ---------- output ----------
        out = 0.0d0
        out(1:12) = [EI, GJ, EA, m_airfoil, Im, x_E, xc_airfoil, EI_z, EI_xz, x_N, z_E, zc_airfoil]
        out(13:14) = [kGA, rhoI]
        ! geometry for drawing the section (fractions of chord)
        out(15:22) = [spar_1_up, spar_1_low, foam_1_up, foam_1_low, spar_2_up, spar_2_low, foam_2_up, foam_2_low]
        out(23:29) = [t_skin, t_skin_reinf, t_spar_1, t_spar_2, t_cap_1_u, t_cap_1_l, t_cap_2_u]
        out(30:32) = [t_cap_2_l, t_side_cap_1, t_side_cap_2]
        out(33:35) = [A1, A2, A3]
        out(36:38) = qt(1:3)              ! closed-cell shear flows for a unit torque (N/m per N.m)
        out(39:40) = [h_spar_1, h_spar_2]

    contains

        subroutine add_row(a, x, z, own)
            real(8), intent(in) :: a, x, z, own
            ns = ns + 1
            sec(:, ns) = [a, x, z, own]
        end subroutine add_row

    end subroutine section_props

end module section_module
