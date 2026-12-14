module plate_module
    !! Mindlin (Reissner-Mindlin) plate finite elements for the bending of a missile fin, and the solvers
    !! for modal and static analysis.
    !!
    !! Element: 4-node quadrilateral MITC4 (Bathe & Dvorkin): bending with 2x2 Gauss points; the transverse
    !! shear strains are interpolated from the covariant strains at the mid-points of the edges, which
    !! removes shear locking for thin plates. A quadrilateral with nodes 3 and 4 equal is a triangle
    !! (pointed tip of a delta fin).
    !!
    !! Degrees of freedom per node: [w bx by]
    !!   w      : deflection (z)
    !!   bx, by : rotations of the normal: in-plane displacements u = z bx, v = z by
    !! Strains: curvatures kx = d bx/dx, ky = d by/dy, kxy = d bx/dy + d by/dx;
    !!          transverse shear gxz = dw/dx + bx, gyz = dw/dy + by.
    !! Stress resultants: [Mx My Mxy] = D [kx ky kxy],  [Qx Qy] = S [gxz gyz] (B = 0: symmetric layup).
    !!
    !! Matrices are symmetric band matrices (lower band, half bandwidth hb): A(d, j) = A(j + d, j).
    !! Eigenproblem K x = lambda M x by subspace iteration with a Sturm sequence check (no LAPACK).
    implicit none
    private
    public :: element_matrices, element_strains, band_add, band_cholesky, band_solve, band_matvec, &
              sturm_count, subspace_iteration

    real(8), parameter :: GP = 0.577350269189625764d0     ! 1/sqrt(3)
    real(8), parameter :: XI_N(4) = [-1.0d0, 1.0d0, 1.0d0, -1.0d0], ETA_N(4) = [-1.0d0, -1.0d0, 1.0d0, 1.0d0]

contains

    subroutine shape(xi, eta, N, dNxi, dNeta)
        real(8), intent(in) :: xi, eta
        real(8), intent(out) :: N(4), dNxi(4), dNeta(4)
        integer :: i
        do i = 1, 4
            N(i) = (1 + XI_N(i) * xi) * (1 + ETA_N(i) * eta) / 4
            dNxi(i) = XI_N(i) * (1 + ETA_N(i) * eta) / 4
            dNeta(i) = ETA_N(i) * (1 + XI_N(i) * xi) / 4
        end do
    end subroutine shape


    subroutine jacobian(x, y, xi, eta, J, detJ)
        !! J = [[x_xi, y_xi], [x_eta, y_eta]]
        real(8), intent(in) :: x(4), y(4), xi, eta
        real(8), intent(out) :: J(2,2), detJ
        real(8) :: N(4), dNxi(4), dNeta(4)
        call shape(xi, eta, N, dNxi, dNeta)
        J(1,1) = sum(dNxi * x);  J(1,2) = sum(dNxi * y)
        J(2,1) = sum(dNeta * x); J(2,2) = sum(dNeta * y)
        detJ = J(1,1) * J(2,2) - J(1,2) * J(2,1)
    end subroutine jacobian


    subroutine covariant_row(x, y, xi, eta, dir, row)
        !! Covariant shear strain e_xi (dir = 1) or e_eta (dir = 2) at (xi, eta) as a row over the 12 dofs
        real(8), intent(in) :: x(4), y(4), xi, eta
        integer, intent(in) :: dir
        real(8), intent(out) :: row(12)
        real(8) :: N(4), dNxi(4), dNeta(4), dN(4), tx, ty
        integer :: i
        call shape(xi, eta, N, dNxi, dNeta)
        if (dir == 1) then
            dN = dNxi
        else
            dN = dNeta
        end if
        tx = sum(dN * x)
        ty = sum(dN * y)
        do i = 1, 4
            row(3 * i - 2) = dN(i)
            row(3 * i - 1) = N(i) * tx
            row(3 * i) = N(i) * ty
        end do
    end subroutine covariant_row


    subroutine b_matrices(x, y, xi, eta, Bb, Bs, detJ)
        !! Bending (curvatures) and MITC4 shear strain matrices at (xi, eta)
        real(8), intent(in) :: x(4), y(4), xi, eta
        real(8), intent(out) :: Bb(3,12), Bs(2,12), detJ
        real(8) :: N(4), dNxi(4), dNeta(4), J(2,2), Ji(2,2), dNx(4), dNy(4)
        real(8) :: rA(12), rC(12), rB(12), rD(12), e(2,12)
        integer :: i
        call shape(xi, eta, N, dNxi, dNeta)
        call jacobian(x, y, xi, eta, J, detJ)
        Ji(1,1) = J(2,2) / detJ;  Ji(1,2) = -J(1,2) / detJ
        Ji(2,1) = -J(2,1) / detJ; Ji(2,2) = J(1,1) / detJ
        ! [d/dx; d/dy] = J^-1 [d/dxi; d/deta]
        dNx = Ji(1,1) * dNxi + Ji(1,2) * dNeta
        dNy = Ji(2,1) * dNxi + Ji(2,2) * dNeta
        Bb = 0.0d0
        do i = 1, 4
            Bb(1, 3 * i - 1) = dNx(i)
            Bb(2, 3 * i) = dNy(i)
            Bb(3, 3 * i - 1) = dNy(i)
            Bb(3, 3 * i) = dNx(i)
        end do
        ! tying points: A (0,-1), C (0,1) for e_xi;  D (-1,0), B (1,0) for e_eta
        call covariant_row(x, y, 0.0d0, -1.0d0, 1, rA)
        call covariant_row(x, y, 0.0d0, 1.0d0, 1, rC)
        call covariant_row(x, y, -1.0d0, 0.0d0, 2, rD)
        call covariant_row(x, y, 1.0d0, 0.0d0, 2, rB)
        e(1,:) = (1 - eta) / 2 * rA + (1 + eta) / 2 * rC
        e(2,:) = (1 - xi) / 2 * rD + (1 + xi) / 2 * rB
        ! [gxz; gyz] = J^-1 [e_xi; e_eta]
        Bs(1,:) = Ji(1,1) * e(1,:) + Ji(1,2) * e(2,:)
        Bs(2,:) = Ji(2,1) * e(1,:) + Ji(2,2) * e(2,:)
    end subroutine b_matrices


    subroutine element_matrices(x, y, D, S, rhoh, rhoI, p, ke, me, fe)
        !! Stiffness ke, consistent mass me and load fe (uniform pressure p) of one element.
        !! D(3,3) bending stiffness, S(2,2) transverse shear stiffness, rhoh mass per area, rhoI rotary inertia.
        real(8), intent(in) :: x(4), y(4), D(3,3), S(2,2), rhoh, rhoI, p
        real(8), intent(out) :: ke(12,12), me(12,12), fe(12)
        real(8) :: Bb(3,12), Bs(2,12), detJ, N(4), dNxi(4), dNeta(4), xi, eta, w
        integer :: a, b, i, j
        ke = 0.0d0
        me = 0.0d0
        fe = 0.0d0
        do a = 1, 2
            do b = 1, 2
                xi = (2 * a - 3) * GP
                eta = (2 * b - 3) * GP
                call b_matrices(x, y, xi, eta, Bb, Bs, detJ)
                w = abs(detJ)
                ke = ke + w * (matmul(transpose(Bb), matmul(D, Bb)) + matmul(transpose(Bs), matmul(S, Bs)))
                call shape(xi, eta, N, dNxi, dNeta)
                do i = 1, 4
                    fe(3 * i - 2) = fe(3 * i - 2) + w * N(i) * p
                    do j = 1, 4
                        me(3 * i - 2, 3 * j - 2) = me(3 * i - 2, 3 * j - 2) + w * rhoh * N(i) * N(j)
                        me(3 * i - 1, 3 * j - 1) = me(3 * i - 1, 3 * j - 1) + w * rhoI * N(i) * N(j)
                        me(3 * i, 3 * j) = me(3 * i, 3 * j) + w * rhoI * N(i) * N(j)
                    end do
                end do
            end do
        end do
    end subroutine element_matrices


    subroutine element_strains(x, y, u, eps)
        !! Curvatures and shear strains [kx ky kxy gxz gyz] at the element centre from the element dofs u(12)
        real(8), intent(in) :: x(4), y(4), u(12)
        real(8), intent(out) :: eps(5)
        real(8) :: Bb(3,12), Bs(2,12), detJ
        call b_matrices(x, y, 0.0d0, 0.0d0, Bb, Bs, detJ)
        eps(1:3) = matmul(Bb, u)
        eps(4:5) = matmul(Bs, u)
    end subroutine element_strains


    ! ------------------------------------------------------------------ band matrices
    subroutine band_add(A, n, hb, g, ae)
        !! Add a 12x12 element matrix with global dof numbers g(12) (0 = removed) to band A
        integer, intent(in) :: n, hb, g(12)
        real(8), intent(inout) :: A(0:hb, n)
        real(8), intent(in) :: ae(12,12)
        integer :: ia, ib
        do ib = 1, 12
            do ia = 1, 12
                if (g(ia) > 0 .and. g(ib) > 0) then
                    if (g(ia) >= g(ib)) A(g(ia) - g(ib), g(ib)) = A(g(ia) - g(ib), g(ib)) + ae(ia, ib)
                end if
            end do
        end do
    end subroutine band_add


    subroutine band_cholesky(A, n, hb, ok)
        integer, intent(in) :: n, hb
        real(8), intent(inout) :: A(0:hb, n)
        logical, intent(out) :: ok
        integer :: i, j, k
        real(8) :: s
        ok = .true.
        do j = 1, n
            s = A(0, j)
            do k = max(1, j - hb), j - 1
                s = s - A(j - k, k)**2
            end do
            if (s <= 0.0d0) then
                ok = .false.
                return
            end if
            A(0, j) = sqrt(s)
            do i = j + 1, min(n, j + hb)
                s = A(i - j, j)
                do k = max(1, i - hb), j - 1
                    s = s - A(i - k, k) * A(j - k, k)
                end do
                A(i - j, j) = s / A(0, j)
            end do
        end do
    end subroutine band_cholesky


    subroutine band_solve(Lf, n, hb, b)
        integer, intent(in) :: n, hb
        real(8), intent(in) :: Lf(0:hb, n)
        real(8), intent(inout) :: b(n)
        integer :: i, k
        do i = 1, n
            do k = max(1, i - hb), i - 1
                b(i) = b(i) - Lf(i - k, k) * b(k)
            end do
            b(i) = b(i) / Lf(0, i)
        end do
        do i = n, 1, -1
            do k = i + 1, min(n, i + hb)
                b(i) = b(i) - Lf(k - i, i) * b(k)
            end do
            b(i) = b(i) / Lf(0, i)
        end do
    end subroutine band_solve


    subroutine band_matvec(A, n, hb, x, y)
        integer, intent(in) :: n, hb
        real(8), intent(in) :: A(0:hb, n), x(n)
        real(8), intent(out) :: y(n)
        integer :: j, d
        y = 0.0d0
        do j = 1, n
            y(j) = y(j) + A(0, j) * x(j)
            do d = 1, min(hb, n - j)
                y(j + d) = y(j + d) + A(d, j) * x(j)
                y(j) = y(j) + A(d, j) * x(j + d)
            end do
        end do
    end subroutine band_matvec


    integer function sturm_count(K, M, n, hb, sigma) result(neg)
        !! Number of eigenvalues below sigma = number of negative pivots of LDL^T(K - sigma M)
        integer, intent(in) :: n, hb
        real(8), intent(in) :: K(0:hb, n), M(0:hb, n), sigma
        real(8), allocatable :: A(:,:), D(:)
        real(8) :: s
        integer :: i, j, kk
        allocate(A(0:hb, n), D(n))
        A = K - sigma * M
        neg = 0
        do j = 1, n
            s = A(0, j)
            do kk = max(1, j - hb), j - 1
                s = s - A(j - kk, kk)**2 * D(kk)
            end do
            if (abs(s) < 1.0d-300) s = 1.0d-300
            D(j) = s
            if (s < 0.0d0) neg = neg + 1
            do i = j + 1, min(n, j + hb)
                s = A(i - j, j)
                do kk = max(1, i - hb), j - 1
                    s = s - A(i - kk, kk) * A(j - kk, kk) * D(kk)
                end do
                A(i - j, j) = s / D(j)
            end do
        end do
    end function sturm_count


    subroutine small_geneig(q, Kr, Mr, lam, Qo)
        !! Dense q x q generalized symmetric eigenproblem Kr Qo = Mr Qo diag(lam), Qo^T Mr Qo = I (Jacobi)
        integer, intent(in) :: q
        real(8), intent(in) :: Kr(q,q), Mr(q,q)
        real(8), intent(out) :: lam(q), Qo(q,q)
        real(8) :: C(q,q), Ci(q,q), A(q,q), V(q,q), t, s, cs, sn, theta, off
        integer :: i, j, k, sweep, idx(q)
        C = 0.0d0
        do j = 1, q
            s = Mr(j,j) - sum(C(j,1:j-1)**2)
            C(j,j) = sqrt(max(s, 1.0d-300))
            do i = j + 1, q
                C(i,j) = (Mr(i,j) - sum(C(i,1:j-1) * C(j,1:j-1))) / C(j,j)
            end do
        end do
        Ci = 0.0d0
        do j = 1, q
            Ci(j,j) = 1.0d0 / C(j,j)
            do i = j + 1, q
                Ci(i,j) = -sum(C(i,j:i-1) * Ci(j:i-1,j)) / C(i,i)
            end do
        end do
        A = matmul(Ci, matmul(Kr, transpose(Ci)))
        A = (A + transpose(A)) / 2
        V = 0.0d0
        do i = 1, q
            V(i,i) = 1.0d0
        end do
        do sweep = 1, 100
            off = 0.0d0
            do i = 1, q - 1
                do j = i + 1, q
                    off = off + A(i,j)**2
                end do
            end do
            if (off <= 1.0d-30 * sum([(A(i,i)**2, i = 1, q)])) exit
            do i = 1, q - 1
                do j = i + 1, q
                    if (abs(A(i,j)) < 1.0d-300) cycle
                    theta = (A(j,j) - A(i,i)) / (2 * A(i,j))
                    t = sign(1.0d0, theta) / (abs(theta) + sqrt(theta**2 + 1))
                    cs = 1 / sqrt(t**2 + 1)
                    sn = t * cs
                    do k = 1, q
                        s = A(k,i)
                        A(k,i) = cs * s - sn * A(k,j)
                        A(k,j) = sn * s + cs * A(k,j)
                    end do
                    do k = 1, q
                        s = A(i,k)
                        A(i,k) = cs * s - sn * A(j,k)
                        A(j,k) = sn * s + cs * A(j,k)
                    end do
                    do k = 1, q
                        s = V(k,i)
                        V(k,i) = cs * s - sn * V(k,j)
                        V(k,j) = sn * s + cs * V(k,j)
                    end do
                end do
            end do
        end do
        do i = 1, q
            lam(i) = A(i,i)
            idx(i) = i
        end do
        do i = 1, q - 1
            do j = i + 1, q
                if (lam(idx(j)) < lam(idx(i))) then
                    k = idx(i); idx(i) = idx(j); idx(j) = k
                end if
            end do
        end do
        lam = lam(idx)
        Qo = matmul(transpose(Ci), V(:, idx))
    end subroutine small_geneig


    subroutine subspace_iteration(K, M, n, hb, p, lam, X, iters, missing)
        !! Lowest p eigenpairs of K x = lambda M x (band matrices, K positive definite)
        integer, intent(in) :: n, hb, p
        real(8), intent(in) :: K(0:hb, n), M(0:hb, n)
        real(8), intent(out) :: lam(p), X(n, p)
        integer, intent(out) :: iters, missing
        real(8), allocatable :: Lf(:,:), Xs(:,:), Y(:,:), Xb(:,:), MXb(:,:), Kr(:,:), Mr(:,:), Qv(:,:)
        real(8), allocatable :: lq(:), lold(:), ratio(:)
        integer :: q, i, j, it, seed
        logical :: ok
        q = min(max(2 * p, p + 8), n)
        allocate(Lf(0:hb, n), Xs(n, q), Y(n, q), Xb(n, q), MXb(n, q), Kr(q, q), Mr(q, q), Qv(q, q))
        allocate(lq(q), lold(q), ratio(n))
        Lf = K
        call band_cholesky(Lf, n, hb, ok)
        if (.not. ok) then
            write(0,*) 'Error: stiffness matrix is not positive definite (is the fin clamped at the root?)'
            stop 2
        end if
        Xs = 0.0d0
        Xs(:, 1) = M(0, :)
        do i = 1, n
            ratio(i) = M(0, i) / K(0, i)
        end do
        do j = 2, q - 1
            i = maxloc(ratio, dim=1)
            Xs(i, j) = 1.0d0
            ratio(i) = -1.0d0
        end do
        seed = 12345
        do i = 1, n
            seed = mod(1103515245 * seed + 12345, 2147483647)
            Xs(i, q) = real(mod(abs(seed), 2001) - 1000, 8) / 1000.0d0
        end do
        lold = 0.0d0
        do it = 1, 500
            do j = 1, q
                call band_matvec(M, n, hb, Xs(:, j), Y(:, j))
                Xb(:, j) = Y(:, j)
                call band_solve(Lf, n, hb, Xb(:, j))
                call band_matvec(M, n, hb, Xb(:, j), MXb(:, j))
            end do
            Kr = matmul(transpose(Xb), Y)
            Mr = matmul(transpose(Xb), MXb)
            Kr = (Kr + transpose(Kr)) / 2
            Mr = (Mr + transpose(Mr)) / 2
            call small_geneig(q, Kr, Mr, lq, Qv)
            Xs = matmul(Xb, Qv)
            iters = it
            if (it > 1) then
                if (maxval(abs(lq(1:p) - lold(1:p)) / abs(lq(1:p))) < 1.0d-11) exit
            end if
            lold = lq
        end do
        lam = lq(1:p)
        X = Xs(:, 1:p)
        missing = sturm_count(K, M, n, hb, lam(p) * (1.0d0 + 1.0d-8)) - p
    end subroutine subspace_iteration

end module plate_module
