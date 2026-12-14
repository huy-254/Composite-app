program plate_calc
    !! Mindlin plate model of a missile fin: modal and / or static analysis (plate_module).
    !!
    !! Input (stdin):
    !!   job nnode nelem nmodes             job: 1 modal, 2 static, 3 both
    !!   nnode lines:  x y fixed            (m; fixed = 1: w = bx = by = 0)
    !!   nelem lines:  n1 n2 n3 n4  D11 D12 D16 D22 D26 D66  S11 S12 S22  rhoh rhoI  p
    !!                 nodes counter-clockwise (n3 = n4 for a triangle); D (N.m), S (N/m) for the
    !!                 shear strains [gxz gyz]; rhoh (kg/m2), rhoI (kg); p pressure (Pa, +z)
    !! Output (stdout):
    !!   modal:  nfound iters missing / lambda(1..nfound) (rad^2/s^2) / modes: nfound x (3 nnode)
    !!           values [w bx by] per node, mass-normalised
    !!   static: 3 nnode displacements [w bx by] per node / nelem x 5 [kx ky kxy gxz gyz] at the
    !!           element centres
    use plate_module
    implicit none
    integer :: job, nn, ne, nm, n, hb, i, j, c, ia, ib, iters, missing, p
    integer, allocatable :: con(:,:), fixed(:), dof(:,:)
    real(8), allocatable :: xy(:,:), prop(:,:), Kb(:,:), Mb(:,:), F(:), lam(:), X(:,:), u(:)
    real(8) :: ke(12,12), me(12,12), fe(12), D(3,3), S(2,2), eps(5), ue(12)
    integer :: g(12)
    logical :: ok

    read(*,*) job, nn, ne, nm
    allocate(xy(2, nn), fixed(nn), con(4, ne), prop(12, ne), dof(3, nn))
    do i = 1, nn
        read(*,*) xy(1, i), xy(2, i), fixed(i)
    end do
    do i = 1, ne
        read(*,*) con(:, i), prop(1:12, i)
    end do
    ! dof numbers (fixed nodes removed), node by node in input order
    n = 0
    do i = 1, nn
        do j = 1, 3
            if (fixed(i) == 1) then
                dof(j, i) = 0
            else
                n = n + 1
                dof(j, i) = n
            end if
        end do
    end do
    if (n == 0) then
        write(0,*) 'Error: every node is fixed'
        stop 2
    end if
    hb = 0
    do i = 1, ne
        do ia = 1, 4
            do ib = 1, 4
                do j = 1, 3
                    do c = 1, 3
                        if (dof(j, con(ia, i)) > 0 .and. dof(c, con(ib, i)) > 0) &
                            hb = max(hb, abs(dof(j, con(ia, i)) - dof(c, con(ib, i))))
                    end do
                end do
            end do
        end do
    end do
    allocate(Kb(0:hb, n), Mb(0:hb, n), F(n))
    Kb = 0.0d0
    Mb = 0.0d0
    F = 0.0d0
    do i = 1, ne
        call props(prop(:, i), D, S)
        call element_matrices(xy(1, con(:, i)), xy(2, con(:, i)), D, S, prop(10, i), prop(11, i), &
                              prop(12, i), ke, me, fe)
        call element_dofs(i, g)          ! triangle (n3 = n4): corner 4 adds to corner 3 (collapsed element)
        call band_add(Kb, n, hb, g, ke)
        call band_add(Mb, n, hb, g, me)
        do ia = 1, 12
            if (g(ia) > 0) F(g(ia)) = F(g(ia)) + fe(ia)
        end do
    end do

    if (job == 1 .or. job == 3) then
        p = min(nm, n)
        allocate(lam(p), X(n, p))
        call subspace_iteration(Kb, Mb, n, hb, p, lam, X, iters, missing)
        write(*, '(3i8)') p, iters, missing
        write(*, '(*(es24.15))') lam
        do j = 1, p
            write(*, '(*(es24.15))') ((full(X(:, j), dof(c, i)), c = 1, 3), i = 1, nn)
        end do
    end if
    if (job == 2 .or. job == 3) then
        call band_cholesky(Kb, n, hb, ok)
        if (.not. ok) then
            write(0,*) 'Error: stiffness matrix is not positive definite (is the fin clamped at the root?)'
            stop 2
        end if
        u = F
        call band_solve(Kb, n, hb, u)
        write(*, '(*(es24.15))') ((full(u, dof(c, i)), c = 1, 3), i = 1, nn)
        do i = 1, ne
            do ia = 1, 4
                do c = 1, 3
                    ue(3 * ia - 3 + c) = full(u, dof(c, con(ia, i)))
                end do
            end do
            call element_strains(xy(1, con(:, i)), xy(2, con(:, i)), ue, eps)
            write(*, '(5es24.15)') eps
        end do
    end if

contains

    subroutine props(q, D, S)
        real(8), intent(in) :: q(:)
        real(8), intent(out) :: D(3,3), S(2,2)
        ! q(1:6) = D11 D12 D16 D22 D26 D66;  q(7:9) = S11 S12 S22;  q(10:12) = rhoh rhoI p
        D(1,1) = q(1); D(1,2) = q(2); D(1,3) = q(3)
        D(2,1) = q(2); D(2,2) = q(4); D(2,3) = q(5)
        D(3,1) = q(3); D(3,2) = q(5); D(3,3) = q(6)
        S(1,1) = q(7); S(1,2) = q(8); S(2,1) = q(8); S(2,2) = q(9)
    end subroutine props

    subroutine element_dofs(ie, g)
        integer, intent(in) :: ie
        integer, intent(out) :: g(12)
        integer :: a, cc
        do a = 1, 4
            do cc = 1, 3
                g(3 * a - 3 + cc) = dof(cc, con(a, ie))
            end do
        end do
    end subroutine element_dofs

    real(8) function full(v, d)
        real(8), intent(in) :: v(:)
        integer, intent(in) :: d
        if (d > 0) then
            full = v(d)
        else
            full = 0.0d0
        end if
    end function full

end program plate_calc
