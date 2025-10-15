import numpy as np
from scipy.linalg import solve

class MatrixGeometricSolver:
    """
    Solve for steady-state probabilities using Matrix Geometric Method
    Following Section 4.1 of the paper
    """
    def __init__(self, matrices):
        """
        Parameters:
        -----------
        matrices : TransitionMatrices
            The transition matrices object
        """
        self.matrices = matrices
        self.r = matrices.r
        self.m = matrices.m
        self.k = matrices.k
        self.n = matrices.n
        
        # Extract matrices
        self.B00 = matrices.B00
        self.B01 = matrices.B01
        self.B10 = matrices.B10
        self.A0 = matrices.A0
        self.A1 = matrices.A1
        self.A2 = matrices.A2
        
        # State dimension for levels >= 1
        self.dim_i = (self.m + self.k) * self.r
        
        # Initialize steady-state probabilities
        self.pi = None
        self.pi_0 = None
        self.pi_levels = []  # π_1, π_2, ..., π_{n+1}
        
        print("✓ Matrix Geometric Solver initialized")
    
    def _compute_rate_matrices(self):
        """
        Compute rate matrices R_j using backward recursion
        R_j = -A2(A1 + R_{j+1}A0 - I)^{-1} for j = 2, ..., n
        R_{n+1} = -A2(A1 + A2 - I)^{-1}
        """
        print("\nComputing rate matrices R_j...")
        
        I = np.eye(self.dim_i)
        R_matrices = []
        
        # Start with R_{n+1} (last level)
        try:
            R_last = -self.A2 @ np.linalg.inv(self.A1 + self.A2 - I)
            R_matrices.append(R_last)
            print(f"  R_{self.n+1} computed")
        except np.linalg.LinAlgError:
            print("  ERROR: Singular matrix at R_{n+1}")
            raise
        
        # Backward recursion for R_n, R_{n-1}, ..., R_2
        for j in range(self.n, 1, -1):
            try:
                R_next = R_matrices[-1]  # R_{j+1}
                R_j = -self.A2 @ np.linalg.inv(self.A1 + R_next @ self.A0 - I)
                R_matrices.append(R_j)
                if j % 5 == 0 or j == 2:  # Print progress
                    print(f"  R_{j} computed")
            except np.linalg.LinAlgError:
                print(f"  ERROR: Singular matrix at R_{j}")
                raise
        
        # Reverse to get [R_2, R_3, ..., R_{n+1}]
        R_matrices.reverse()
        
        print(f"✓ All {len(R_matrices)} rate matrices computed")
        return R_matrices
    
    def _compute_R_star_matrices(self, R_matrices):
        """
        Compute R* matrices for geometric relationship
        R*_j = R_2 * R_3 * ... * R_j
        """
        print("\nComputing R* matrices...")
        
        R_star = []
        R_product = np.eye(self.dim_i)
        
        for j, R_j in enumerate(R_matrices, start=2):
            R_product = R_product @ R_j
            R_star.append(R_product.copy())
            if j % 5 == 0 or j == len(R_matrices) + 1:
                print(f"  R*_{j} computed")
        
        print(f"✓ All {len(R_star)} R* matrices computed")
        return R_star
    
    def solve(self):
        """
        Solve for steady-state probabilities π
        Returns: π = [π_0, π_1, π_2, ..., π_{n+1}]
        """
        print("\n" + "="*60)
        print("SOLVING FOR STEADY-STATE PROBABILITIES")
        print("="*60)
        
        # Step 1: Compute rate matrices
        R_matrices = self._compute_rate_matrices()
        
        # Step 2: Compute R* matrices
        R_star = self._compute_R_star_matrices(R_matrices)
        
        # Step 3: Compute G matrix for normalization
        print("\nComputing G matrix for normalization...")
        I = np.eye(self.dim_i)
        G = I.copy()
        for R_s in R_star:
            G = G + R_s
        G_sum = G @ np.ones((self.dim_i, 1))
        print("✓ G matrix computed")
        
        # Step 4: Set up system to solve for π_0 and π_1
        print("\nSolving for π_0 and π_1...")
        
        # We need to solve:
        # π_0 * (B00 - I) + π_1 * B10 = 0  ... (equation 1)
        # π_0 * B01 + π_1 * (A1 + R_2*A0 - I) = 0  ... (equation 2)
        # π_0 * e + π_1 * G_sum = 1  ... (normalization)
        
        I_r = np.eye(self.r)
        I_i = np.eye(self.dim_i)
        R_2 = R_matrices[0]
        
        # Total unknowns: r (for π_0) + dim_i (for π_1) = r + dim_i
        total_unknowns = self.r + self.dim_i
        
        # Build coefficient matrix (we need total_unknowns equations)
        # We have: r equations from (B00-I), dim_i equations from (A1+R2*A0-I)
        # That's r + dim_i equations, but we need to replace one with normalization
        
        # Method: Use all equations except the last one, replace with normalization
        
        # Equation set 1: π_0*(B00-I) + π_1*B10 = 0  [r equations]
        eq1_left = self.B00 - I_r  # r x r
        eq1_right = self.B10.T  # dim_i x r -> r x dim_i (transposed)
        
        # Equation set 2: π_0*B01 + π_1*(A1+R2*A0-I) = 0  [dim_i equations]
        eq2_left = self.B01.T  # dim_i x r (transposed from r x dim_i)
        eq2_right = (self.A1 + R_2 @ self.A0 - I_i).T  # dim_i x dim_i (transposed)
        
        # Stack equations (transposed because we're solving π*A=b not A*π=b)
        # [π_0, π_1] * [eq1_left^T, eq2_left] = [0]
        #              [eq1_right,  eq2_right]   [0]
        
        # This is equivalent to:
        # [eq1_left, eq1_right^T] * [π_0^T] = [0]
        # [eq2_left, eq2_right  ]   [π_1^T]   [0]
        
        A_upper = np.hstack([eq1_left.T, eq1_right])  # r x (r + dim_i)
        A_middle = np.hstack([eq2_left, eq2_right.T])  # dim_i x (r + dim_i)
        
        # Use first r-1 equations from upper and all dim_i equations from middle
        # Then add normalization equation
        A_equations = np.vstack([A_upper[:-1, :], A_middle])  # (r-1+dim_i) x (r+dim_i)
        
        # Normalization equation: π_0*e + π_1*G_sum^T = 1
        e_r = np.ones((self.r, 1))
        norm_eq = np.hstack([e_r.flatten(), G_sum.flatten()])  # 1 x (r + dim_i)
        
        # Final system matrix
        A_system = np.vstack([A_equations, norm_eq])  # (r + dim_i) x (r + dim_i)
        
        # Right-hand side
        b_system = np.zeros(total_unknowns)
        b_system[-1] = 1.0  # Last equation is normalization
        
        print(f"  System matrix size: {A_system.shape}")
        print(f"  RHS vector size: {b_system.shape}")
        
        # Solve the system
        try:
            solution = solve(A_system, b_system)
            self.pi_0 = solution[:self.r]
            self.pi_1 = solution[self.r:]
            
            print(f"✓ π_0 computed (dim={len(self.pi_0)})")
            print(f"✓ π_1 computed (dim={len(self.pi_1)})")
            
            # Check if probabilities are non-negative
            if np.any(self.pi_0 < -1e-10) or np.any(self.pi_1 < -1e-10):
                print("⚠ WARNING: Some probabilities are negative")
                print(f"  Min π_0: {np.min(self.pi_0):.2e}")
                print(f"  Min π_1: {np.min(self.pi_1):.2e}")
                # Clip small negative values to zero
                self.pi_0 = np.maximum(self.pi_0, 0)
                self.pi_1 = np.maximum(self.pi_1, 0)
            
        except np.linalg.LinAlgError as e:
            print(f"ERROR: Could not solve linear system: {e}")
            raise
        
        # Step 5: Compute π_j for j = 2, ..., n+1 using geometric relationship
        print("\nComputing π_j for j=2,...,n+1 using geometric relationship...")
        
        self.pi_levels = [self.pi_1]
        
        for j in range(2, self.n + 2):
            pi_j = self.pi_1 @ R_star[j-2]
            self.pi_levels.append(pi_j)
            if j % 5 == 0 or j == self.n + 1:
                print(f"  π_{j} computed")
        
        print(f"✓ All {len(self.pi_levels)} level probabilities computed")
        
        # Step 6: Combine all probabilities
        print("\nCombining steady-state probabilities...")
        self.pi = np.concatenate([self.pi_0] + self.pi_levels)
        
        # Verify normalization
        pi_sum = np.sum(self.pi)
        print(f"\nVerification:")
        print(f"  Sum of π: {pi_sum:.10f}")
        print(f"  Deviation from 1.0: {abs(pi_sum - 1.0):.2e}")
        
        if np.isclose(pi_sum, 1.0, atol=1e-6):
            print("✓ Steady-state probabilities are properly normalized")
        else:
            print("⚠ WARNING: Probabilities not perfectly normalized")
            # Renormalize
            self.pi = self.pi / pi_sum
            self.pi_0 = self.pi_0 / pi_sum
            self.pi_1 = self.pi_1 / pi_sum
            for i in range(len(self.pi_levels)):
                self.pi_levels[i] = self.pi_levels[i] / pi_sum
            print("  Probabilities have been renormalized")
        
        print("\n" + "="*60)
        print("STEADY-STATE SOLUTION COMPLETE")
        print("="*60)
        
        return self.pi    
    def get_level_probabilities(self):
        """
        Return probabilities for each level
        Returns: dict with π_0, π_1, ..., π_{n+1}
        """
        if self.pi is None:
            raise ValueError("Must call solve() first")
        
        level_probs = {'pi_0': self.pi_0}
        for j in range(1, self.n + 2):
            level_probs[f'pi_{j}'] = self.pi_levels[j-1]
        
        return level_probs
    
    def get_statistics(self):
        """Return statistics about the solution"""
        if self.pi is None:
            raise ValueError("Must call solve() first")
        
        # Probability system is empty
        P_0 = np.sum(self.pi_0)
        
        # Probability system is full
        P_n_plus_1 = np.sum(self.pi_levels[-1])
        
        # Server utilization
        U = 1 - P_0
        
        return {
            'P_0': P_0,
            'P_blocking': P_n_plus_1,
            'utilization': U,
            'total_states': len(self.pi),
            'num_levels': self.n + 2
        }