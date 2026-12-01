module beam_module
    !! Coupled bending-torsion beam finite elements and the solvers for modal and static analysis.
    !! Port of BernoulliBeam.m and TimoshenkoBeam.m (same element matrices).
    !!
    !! Degrees of freedom per node: [w theta phi u psi]
    !!   w, theta : vertical deflection and its rotation      phi : twist
    !!   u, psi   : in-plane (chordwise) deflection and its rotation
    !! Matrices are stored as symmetric band matrices (lower band, half bandwidth HB):
    !!   A(d, j) = A(j + d, j),  d = 0..HB
    !! The generalized eigenproblem K x = lambda M x is solved by subspace iteration
    !! (Bathe), with a Sturm sequence check, so no external library (LAPACK) is needed.
    implicit none
    private
    public :: HB, element_matrices, band_add, band_cholesky, band_solve, band_matvec, sturm_count, &
              subspace_iteration

    integer, parameter :: HB = 9

contains

    subroutine element_matrices(theory, L, EI, GIp, rhoA, Im, e, EIz, EIxz, ez, kGA, rhoI, ke, me)
        !! 10x10 element stiffness and mass matrices. theory 1 = Euler-Bernoulli, 2 = Timoshenko.
        integer, intent(in) :: theory
        real(8), intent(in) :: L, EI, GIp, rhoA, Im, e, EIz, EIxz, ez, kGA, rhoI
        real(8), intent(out) :: ke(10,10), me(10,10)
        integer, parameter :: iw(4) = [1, 2, 6, 7], ip(2) = [3, 8], iu(4) = [4, 5, 9, 10]
        real(8) :: H(4,4), Mh(4,4), Nc(4,2), k1(4,4), m1(4,4), m3(4,2), G0(4,4), p
        real(8) :: a1, a2, a3, a4, a5, a6, b1, b2, b3
        ke = 0.0d0
        me = 0.0d0
        H = reshape([12.0d0, 6*L, -12.0d0, 6*L, &
                     6*L, 4*L**2, -6*L, 2*L**2, &
                     -12.0d0, -6*L, 12.0d0, -6*L, &
                     6*L, 2*L**2, -6*L, 4*L**2], [4, 4]) / L**3
        Mh = reshape([156.0d0, 22*L, 54.0d0, -13*L, &
                      22*L, 4*L**2, 13*L, -3*L**2, &
                      54.0d0, 13*L, 156.0d0, -22*L, &
                      -13*L, -3*L**2, -22*L, 4*L**2], [4, 4]) * L / 420
        ! integral of N_w^T * N_phi (columns: phi1, phi2)
        Nc = reshape([7.0d0/20, L/20, 3.0d0/20, -L/30, &
                      3.0d0/20, L/30, 7.0d0/20, -L/20], [4, 2]) * L
        if (theory == 2 .and. kGA > 0.0d0 .and. kGA < huge(1.0d0) / 10) then
            p = 12 * EI / (kGA * L**2)
        else
            p = 0.0d0
        end if
        if (theory == 1) then
            k1 = EI * H
            m1 = rhoA * Mh
            m3 = -rhoA * e * Nc
            ke(iu, iu) = EIz * H
            ke(iw, iu) = EIxz * H
        else
            k1 = EI / ((1 + p) * L**3) * reshape([12.0d0, 6*L, -12.0d0, 6*L, &
                                                  6*L, (4 + p)*L**2, -6*L, (2 - p)*L**2, &
                                                  -12.0d0, -6*L, 12.0d0, -6*L, &
                                                  6*L, (2 - p)*L**2, -6*L, (4 + p)*L**2], [4, 4])
            a1 = 70*p**2 + 147*p + 78
            a2 = (35*p**2 + 77*p + 44) * L / 4
            a3 = 35*p**2 + 63*p + 27
            a4 = (35*p**2 + 63*p + 26) * L / 4
            a5 = (7*p**2 + 14*p + 8) * L**2 / 4
            a6 = (7*p**2 + 14*p + 6) * L**2 / 4
            m1 = rhoA * L / (210 * (1 + p)**2) * reshape([a1, a2, a3, -a4, &
                                                          a2, a5, a4, -a6, &
                                                          a3, a4, a1, -a2, &
                                                          -a4, -a6, -a2, a5], [4, 4])
            b1 = (15*p - 3) * L
            b2 = (10*p**2 + 5*p + 4) * L**2
            b3 = (5*p**2 - 5*p - 1) * L**2
            m1 = m1 + rhoI / (30 * (1 + p)**2 * L) * reshape([36.0d0, -b1, -36.0d0, -b1, &
                                                             -b1, b2, b1, b3, &
                                                             -36.0d0, b1, 36.0d0, b1, &
                                                             -b1, b3, b1, b2], [4, 4])
            m3 = -rhoA * e * L / (1 + p) * reshape([(20*p + 21)/60, (5*p + 6)*L/120, (10*p + 9)/60, &
                                                    -(5*p + 4)*L/120, &
                                                    (10*p + 9)/60, (5*p + 4)*L/120, (20*p + 21)/60, &
                                                    -(5*p + 6)*L/120], [4, 2])
            G0 = reshape([0.0d0, 0.0d0, 0.0d0, 0.0d0, &
                          0.0d0, 1.0d0, 0.0d0, -1.0d0, &
                          0.0d0, 0.0d0, 0.0d0, 0.0d0, &
                          0.0d0, -1.0d0, 0.0d0, 1.0d0], [4, 4]) / L
            ke(iu, iu) = EIz * H
            ke(iw, iu) = EIxz / (1 + p) * (H + p * G0)
        end if
        ke(iw, iw) = k1
        ke(ip, ip) = GIp / L * reshape([1.0d0, -1.0d0, -1.0d0, 1.0d0], [2, 2])
        ke(iu, iw) = transpose(ke(iw, iu))
        me(iw, iw) = m1
        me(ip, ip) = Im * L * reshape([1.0d0/3, 1.0d0/6, 1.0d0/6, 1.0d0/3], [2, 2])
        me(iu, iu) = rhoA * Mh
        me(iw, ip) = m3
        me(ip, iw) = transpose(m3)
        me(iu, ip) = -rhoA * ez * Nc
        me(ip, iu) = transpose(me(iu, ip))
    end subroutine element_matrices


    subroutine band_add(A, n, g, ae)
        !! Add a 10x10 element matrix with global dof numbers g(10) (0 = removed) to band A
        integer, intent(in) :: n, g(10)
        real(8), intent(inout) :: A(0:HB, n)
        real(8), intent(in) :: ae(10,10)
        integer :: ia, ib
        do ib = 1, 10
            do ia = 1, 10
                if (g(ia) > 0 .and. g(ib) > 0) then
                    if (g(ia) >= g(ib)) A(g(ia) - g(ib), g(ib)) = A(g(ia) - g(ib), g(ib)) + ae(ia, ib)
                end if
            end do
        end do
    end subroutine band_add


    subroutine band_cholesky(A, n, ok)
        !! In-place Cholesky factor A = L L^T of a positive definite band matrix
        integer, intent(in) :: n
        real(8), intent(inout) :: A(0:HB, n)
        logical, intent(out) :: ok
        integer :: i, j, k
        real(8) :: s
        ok = .true.
        do j = 1, n
            s = A(0, j)
            do k = max(1, j - HB), j - 1
                s = s - A(j - k, k)**2
            end do
            if (s <= 0.0d0) then
                ok = .false.
                return
            end if
            A(0, j) = sqrt(s)
            do i = j + 1, min(n, j + HB)
                s = A(i - j, j)
                do k = max(1, i - HB), j - 1
                    s = s - A(i - k, k) * A(j - k, k)
                end do
                A(i - j, j) = s / A(0, j)
            end do
        end do
    end subroutine band_cholesky


    subroutine band_solve(Lf, n, b)
        !! Solve (L L^T) x = b in place, Lf from band_cholesky
        integer, intent(in) :: n
        real(8), intent(in) :: Lf(0:HB, n)
        real(8), intent(inout) :: b(n)
        integer :: i, k
        do i = 1, n
            do k = max(1, i - HB), i - 1
                b(i) = b(i) - Lf(i - k, k) * b(k)
            end do
            b(i) = b(i) / Lf(0, i)
        end do
        do i = n, 1, -1
            do k = i + 1, min(n, i + HB)
                b(i) = b(i) - Lf(k - i, i) * b(k)
            end do
            b(i) = b(i) / Lf(0, i)
        end do
    end subroutine band_solve


    subroutine band_matvec(A, n, x, y)
        integer, intent(in) :: n
        real(8), intent(in) :: A(0:HB, n), x(n)
        real(8), intent(out) :: y(n)
        integer :: j, d
        y = 0.0d0
        do j = 1, n
            y(j) = y(j) + A(0, j) * x(j)
            do d = 1, min(HB, n - j)
                y(j + d) = y(j + d) + A(d, j) * x(j)
                y(j) = y(j) + A(d, j) * x(j + d)
            end do
        end do
    end subroutine band_matvec


    integer function sturm_count(K, M, n, sigma) result(neg)
        !! Number of eigenvalues below sigma = number of negative pivots of LDL^T(K - sigma M)
        integer, intent(in) :: n
        real(8), intent(in) :: K(0:HB, n), M(0:HB, n), sigma
        real(8) :: A(0:HB, n), D(n), s
        integer :: i, j, kk
        A = K - sigma * M
        neg = 0
        do j = 1, n
            s = A(0, j)
            do kk = max(1, j - HB), j - 1
                s = s - A(j - kk, kk)**2 * D(kk)
            end do
            if (abs(s) < 1.0d-300) s = 1.0d-300
            D(j) = s
            if (s < 0.0d0) neg = neg + 1
            do i = j + 1, min(n, j + HB)
                s = A(i - j, j)
                do kk = max(1, i - HB), j - 1
                    s = s - A(i - kk, kk) * A(j - kk, kk) * D(kk)
                end do
                A(i - j, j) = s / D(j)
            end do
        end do
    end function sturm_count


    subroutine small_geneig(q, Kr, Mr, lam, Qo)
        !! Dense q x q generalized symmetric eigenproblem Kr Qo = Mr Qo diag(lam), Qo^T Mr Qo = I
        integer, intent(in) :: q
        real(8), intent(in) :: Kr(q,q), Mr(q,q)
        real(8), intent(out) :: lam(q), Qo(q,q)
        real(8) :: C(q,q), Ci(q,q), A(q,q), V(q,q), t, s, cs, sn, theta, off
        integer :: i, j, k, sweep, idx(q)
        ! Cholesky Mr = C C^T
        C = 0.0d0
        do j = 1, q
            s = Mr(j,j) - sum(C(j,1:j-1)**2)
            C(j,j) = sqrt(max(s, 1.0d-300))
            do i = j + 1, q
                C(i,j) = (Mr(i,j) - sum(C(i,1:j-1) * C(j,1:j-1))) / C(j,j)
            end do
        end do
        ! inverse of the lower triangular C
        Ci = 0.0d0
        do j = 1, q
            Ci(j,j) = 1.0d0 / C(j,j)
            do i = j + 1, q
                Ci(i,j) = -sum(C(i,j:i-1) * Ci(j:i-1,j)) / C(i,i)
            end do
        end do
        A = matmul(Ci, matmul(Kr, transpose(Ci)))
        A = (A + transpose(A)) / 2
        ! cyclic Jacobi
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
                    ! rotate rows/columns i, j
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
        ! sort ascending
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


    subroutine subspace_iteration(K, M, n, p, lam, X, iters, missing)
        !! Lowest p eigenpairs of K x = lambda M x (band matrices, K positive definite).
        !! X(:, 1:p) are M-orthonormal eigenvectors. missing = eigenvalues found by the Sturm
        !! check below lam(p) that the iteration did not return (0 when all is well).
        integer, intent(in) :: n, p
        real(8), intent(in) :: K(0:HB, n), M(0:HB, n)
        real(8), intent(out) :: lam(p), X(n, p)
        integer, intent(out) :: iters, missing
        real(8), allocatable :: Lf(:,:), Xs(:,:), Y(:,:), Xb(:,:), MXb(:,:), Kr(:,:), Mr(:,:), Qv(:,:)
        real(8), allocatable :: lq(:), lold(:), ratio(:)
        integer :: q, i, j, it, seed
        logical :: ok
        q = min(max(2 * p, p + 8), n)
        allocate(Lf(0:HB, n), Xs(n, q), Y(n, q), Xb(n, q), MXb(n, q), Kr(q, q), Mr(q, q), Qv(q, q))
        allocate(lq(q), lold(q), ratio(n))
        Lf = K
        call band_cholesky(Lf, n, ok)
        if (.not. ok) then
            write(0,*) 'Error: stiffness matrix is not positive definite (missing supports?)'
            stop 2
        end if
        ! starting vectors (Bathe): diag(M), unit vectors at the largest m_ii/k_ii, a pseudo-random one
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
                call band_matvec(M, n, Xs(:, j), Y(:, j))
                Xb(:, j) = Y(:, j)
                call band_solve(Lf, n, Xb(:, j))
                call band_matvec(M, n, Xb(:, j), MXb(:, j))
            end do
            Kr = matmul(transpose(Xb), Y)
            Mr = matmul(transpose(Xb), MXb)
            Kr = (Kr + transpose(Kr)) / 2
            Mr = (Mr + transpose(Mr)) / 2
            call small_geneig(q, Kr, Mr, lq, Qv)
            Xs = matmul(Xb, Qv)
            iters = it
            if (it > 1) then
                if (maxval(abs(lq(1:p) - lold(1:p)) / abs(lq(1:p))) < 1.0d-12) exit
            end if
            lold = lq
        end do
        lam = lq(1:p)
        X = Xs(:, 1:p)
        missing = sturm_count(K, M, n, lam(p) * (1.0d0 + 1.0d-8)) - p
    end subroutine subspace_iteration

end module beam_module
