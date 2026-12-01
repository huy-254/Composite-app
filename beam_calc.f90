program beam_calc
    !! Modal and static analysis of the equivalent beam (see beam.f90).
    !!
    !! Input (stdin, list-directed, SI units):
    !!   ne L theory nmodes do_static       (elements, element length, 1 = Euler-Bernoulli / 2 = Timoshenko,
    !!                                       number of modes, 1 = also solve K d = F)
    !!   ne lines: EI GJ m Im e EIz EIxz ez kGA rhoI     (element values)
    !!   ncons, then ncons constrained global dof numbers (dof = 5*(node-1) + k, k = 1..5)
    !!   if do_static: (ne+1) lines "Fw Mphi" (nodal force on w and moment on phi)
    !! Output:
    !!   nmodes iterations missing
    !!   nmodes lines: lambda (= omega^2) and the kinetic-energy fractions [vertical, torsion, in-plane]
    !!   nmodes blocks of ndof values: mass-normalised mode shapes (0 at constrained dofs)
    !!   if do_static: ndof values of the static deflection
    use beam_module
    implicit none
    integer :: ne, theory, nmodes, do_static, ncons, ndof, n, i, j, c, iters, missing, g(10), grp
    real(8) :: L, props(10)
    real(8) :: ke(10,10), me(10,10)
    integer, allocatable :: cons(:), active(:)
    real(8), allocatable :: K(:,:), M(:,:), lam(:), X(:,:), F(:), Fa(:), d(:), v(:), vg(:), Mv(:), E(:)
    real(8), allocatable :: P(:,:)

    read(*,*) ne, L, theory, nmodes, do_static
    allocate(P(10, ne))
    do i = 1, ne
        read(*,*) P(:, i)
    end do
    read(*,*) ncons
    allocate(cons(ncons))
    if (ncons > 0) read(*,*) cons
    ndof = 5 * (ne + 1)
    ! active dof numbering (0 = constrained)
    allocate(active(ndof))
    active = 1
    do c = 1, ncons
        active(cons(c)) = 0
    end do
    n = 0
    do i = 1, ndof
        if (active(i) == 1) then
            n = n + 1
            active(i) = n
        end if
    end do
    allocate(K(0:HB, n), M(0:HB, n))
    K = 0.0d0
    M = 0.0d0
    do j = 1, ne
        props = P(:, j)
        call element_matrices(theory, L, props(1), props(2), props(3), props(4), props(5), props(6), &
                              props(7), props(8), props(9), props(10), ke, me)
        do i = 1, 10
            g(i) = active(5 * (j - 1) + i)
        end do
        call band_add(K, n, g, ke)
        call band_add(M, n, g, me)
    end do

    nmodes = min(nmodes, n)
    allocate(lam(nmodes), X(n, nmodes), v(ndof), vg(n), Mv(n), E(3))
    if (nmodes > 0) then
        call subspace_iteration(K, M, n, nmodes, lam, X, iters, missing)
    else
        iters = 0
        missing = 0
    end if
    write(*,'(3I10)') nmodes, iters, missing
    do j = 1, nmodes
        ! kinetic energy of each group of dofs: [w, theta], [phi], [u, psi]
        do grp = 1, 3
            vg = 0.0d0
            do i = 1, ndof
                if (active(i) > 0) then
                    c = mod(i - 1, 5) + 1
                    if ((grp == 1 .and. c <= 2) .or. (grp == 2 .and. c == 3) .or. (grp == 3 .and. c >= 4)) &
                        vg(active(i)) = X(active(i), j)
                end if
            end do
            call band_matvec(M, n, vg, Mv)
            E(grp) = dot_product(vg, Mv)
        end do
        write(*,'(4ES24.15)') lam(j), E / sum(E)
    end do
    do j = 1, nmodes
        v = 0.0d0
        do i = 1, ndof
            if (active(i) > 0) v(i) = X(active(i), j)
        end do
        write(*,'(5ES24.15)') v
    end do

    if (do_static == 1) then
        allocate(F(ndof), Fa(n), d(n))
        F = 0.0d0
        do i = 1, ne + 1
            read(*,*) F(5 * (i - 1) + 1), F(5 * (i - 1) + 3)
        end do
        do i = 1, ndof
            if (active(i) > 0) Fa(active(i)) = F(i)
        end do
        block
            real(8), allocatable :: Lf(:,:)
            logical :: ok
            allocate(Lf(0:HB, n))
            Lf = K
            call band_cholesky(Lf, n, ok)
            if (.not. ok) then
                write(0,*) 'Error: stiffness matrix is not positive definite (missing supports?)'
                stop 2
            end if
            d = Fa
            call band_solve(Lf, n, d)
        end block
        v = 0.0d0
        do i = 1, ndof
            if (active(i) > 0) v(i) = d(active(i))
        end do
        write(*,'(5ES24.15)') v
    end if
end program beam_calc
