import numpy as np
from scipy.linalg import kron

class TransitionMatrices:
    """
    Build transition probability matrices for MAP/PH/1/n queue
    Following equations from Section 3 of the paper
    """
    def __init__(self, dmap, ph_ingress, ph_egress, params):
        """
        Parameters:
        -----------
        dmap : DMAP
            Discrete-time Markovian Arrival Process
        ph_ingress : PhaseType
            Phase-type distribution for ingress processing
        ph_egress : PhaseType
            Phase-type distribution for egress processing
        params : dict
            System parameters containing:
            - n: buffer size
            - alpha1, alpha2, alpha3: ingress table hit probabilities
            - gamma1, gamma2, gamma3: ingress table miss probabilities
            - omega1, omega2: egress table hit probabilities
            - eta1, eta2, eta3: egress table miss probabilities
        """
        self.dmap = dmap
        self.ph_ingress = ph_ingress
        self.ph_egress = ph_egress
        self.params = params
        
        # Extract dimensions
        self.r = dmap.r  # DMAP phases
        self.m = ph_ingress.m  # Ingress phases (flow tables)
        self.k = ph_egress.m  # Egress phases (flow tables)
        self.n = params['n']  # Buffer size
        
        # Extract probabilities
        self.alpha1 = params['alpha1']
        self.alpha2 = params['alpha2']
        self.alpha3 = params['alpha3']
        self.gamma1 = params['gamma1']
        self.gamma2 = params['gamma2']
        self.gamma3 = params['gamma3']
        self.omega1 = params['omega1']
        self.omega2 = params['omega2']
        self.eta1 = params['eta1']
        self.eta2 = params['eta2']
        self.eta3 = params['eta3']
        
        # Validate probabilities
        self._validate_params()
        
        # Build matrices
        self.B00, self.B01, self.B10 = self._build_boundary_blocks()
        self.A0, self.A1, self.A2 = self._build_transition_blocks()
        
        print("✓ Transition matrices constructed")
    
    def _validate_params(self):
        """Validate probability constraints"""
        assert np.isclose(self.alpha1 + self.alpha2 + self.alpha3, 1.0), \
            "alpha probabilities must sum to 1"
        assert np.isclose(self.gamma1 + self.gamma2 + self.gamma3, 1.0), \
            "gamma probabilities must sum to 1"
        assert np.isclose(self.omega1 + self.omega2, 1.0), \
            "omega probabilities must sum to 1"
        assert np.isclose(self.eta1 + self.eta2 + self.eta3, 1.0), \
            "eta probabilities must sum to 1"
        
        print("✓ Probability parameters validated")
    
    def _build_boundary_blocks(self):
        """
        Build boundary blocks B00, B01, B10
        These handle transitions when system is empty (level 0)
        """
        D0 = self.dmap.D0
        D1 = self.dmap.D1
        S = self.ph_ingress.S
        S0 = self.ph_ingress.S0.flatten()
        S1 = self.ph_ingress.S1.flatten()
        E = self.ph_egress.S
        E0 = self.ph_egress.S0.flatten()
        E1 = self.ph_egress.S1.flatten()
        beta = self.ph_ingress.beta.reshape(-1, 1)  # Column vector
        rho = self.ph_egress.beta.reshape(-1, 1)
        
        # B00: System empty, no arrival (r x r)
        B00 = D0
        
        # B01: System empty, one arrival - packet enters ingress (r x (m+k)r)
        # beta ⊗ D1: (m x 1) ⊗ (r x r) = (mr x r)
        # We need to transpose to get (r x mr)
        beta_D1 = kron(beta, D1).T
        zeros_egress = np.zeros((self.r, self.k * self.r))
        B01 = np.hstack([beta_D1, zeros_egress])
        
        # B10: One packet being served, completes service ((m+k)r x r)
        # From ingress processing - packet exits system
        # S0 ⊗ D0: (m x 1) ⊗ (r x r) = (mr x r)
        S0_col = S0.reshape(-1, 1)
        E0_col = E0.reshape(-1, 1)
        S1_col = S1.reshape(-1, 1)
        E1_col = E1.reshape(-1, 1)
        
        delta1_ingress = (self.gamma2 * kron(S0_col, D0) +
                         self.gamma3 * kron(S0_col, D0) +
                         self.alpha3 * kron(S1_col, D0))
        
        # From egress processing - packet exits system
        delta2_egress = (self.eta2 * kron(E0_col, D0) +
                        self.eta3 * kron(E0_col, D0) +
                        self.omega2 * kron(E1_col, D0))
        
        B10 = np.vstack([delta1_ingress, delta2_egress])
        
        return B00, B01, B10
    
    def _build_transition_blocks(self):
        """
        Build transition blocks A0, A1, A2 for levels 1 to n
        A0: Level decrease (packet completes service)
        A1: Level stays same (no arrival, or arrival with departure)
        A2: Level increase (arrival, no departure)
        """
        D0 = self.dmap.D0
        D1 = self.dmap.D1
        S = self.ph_ingress.S
        S0 = self.ph_ingress.S0.flatten()
        S1 = self.ph_ingress.S1.flatten()
        E = self.ph_egress.S
        E0 = self.ph_egress.S0.flatten()
        E1 = self.ph_egress.S1.flatten()
        beta = self.ph_ingress.beta
        rho = self.ph_egress.beta
        
        def outer_kron(vec1, vec2, mat):
            """
            Compute (vec1 ⊗ vec2^T) ⊗ mat
            This creates the proper transition structure
            """
            # vec1: m-dimensional, vec2: m-dimensional, mat: r x r
            # Result should be (m*r) x (m*r)
            outer = np.outer(vec1, vec2)  # m x m
            return kron(outer, mat)  # (m*r) x (m*r)
        
        # A0: Packet departure ((m+k)r x (m+k)r)
        # Upper left: From ingress, next packet enters ingress
        delta3 = (self.gamma2 * outer_kron(S0, beta, D0) +
                 self.gamma3 * outer_kron(S0, beta, D0) +
                 self.alpha3 * outer_kron(S1, beta, D0))
        
        # Lower left: From egress, next packet enters ingress
        delta4 = (self.eta2 * outer_kron(E0, beta, D0) +
                 self.eta3 * outer_kron(E0, beta, D0) +
                 self.omega2 * outer_kron(E1, beta, D0))
        
        # Upper right and lower right are zeros
        zeros_upper_right = np.zeros((self.m * self.r, self.k * self.r))
        zeros_lower_right = np.zeros((self.k * self.r, self.k * self.r))
        
        A0_upper = np.hstack([delta3, zeros_upper_right])
        A0_lower = np.hstack([delta4, zeros_lower_right])
        A0 = np.vstack([A0_upper, A0_lower])
        
        # A2: Packet arrival ((m+k)r x (m+k)r)
        # Upper left: Ingress processing continues, new arrival
        sigma1 = (kron(S, D1) +
                 self.gamma1 * outer_kron(S0, beta, D1) +
                 self.alpha1 * outer_kron(S1, beta, D1))
        
        # Upper right: From ingress to egress with arrival
        sigma2 = self.alpha2 * outer_kron(S1, rho, D1)
        
        # Lower left: zeros (can't go from egress back to ingress)
        zeros_lower_left = np.zeros((self.k * self.r, self.m * self.r))
        
        # Lower right: Egress processing continues, new arrival
        sigma3 = (kron(E, D1) +
                 self.eta1 * outer_kron(E0, rho, D1) +
                 self.omega1 * outer_kron(E1, rho, D1))
        
        A2_upper = np.hstack([sigma1, sigma2])
        A2_lower = np.hstack([zeros_lower_left, sigma3])
        A2 = np.vstack([A2_upper, A2_lower])
        
        # A1: No level change ((m+k)r x (m+k)r)
        # Upper left: Ingress processing, no net change
        tau1 = (kron(S, D0) +
               self.alpha3 * outer_kron(S1, beta, D1) +
               self.gamma3 * outer_kron(S0, beta, D1) +
               self.gamma2 * outer_kron(S0, beta, D1) +
               self.gamma1 * outer_kron(S0, beta, D0) +
               self.alpha1 * outer_kron(S1, beta, D0))
        
        # Upper right: Ingress to egress, no net change
        tau2 = self.alpha2 * outer_kron(S1, rho, D0)
        
        # Lower left: Egress to ingress (with simultaneous departure/arrival)
        tau3 = (self.eta2 * outer_kron(E0, beta, D1) +
               self.eta3 * outer_kron(E0, beta, D1) +
               self.omega2 * outer_kron(E1, beta, D1))
        
        # Lower right: Egress processing, no net change
        tau4 = (kron(E, D0) +
               self.eta1 * outer_kron(E0, rho, D0) +
               self.omega1 * outer_kron(E1, rho, D0))
        
        A1_upper = np.hstack([tau1, tau2])
        A1_lower = np.hstack([tau3, tau4])
        A1 = np.vstack([A1_upper, A1_lower])
        
        return A0, A1, A2
    
    def get_transition_matrix(self):
        """Construct full transition matrix P"""
        dim_0 = self.r
        dim_i = (self.m + self.k) * self.r
        total_dim = dim_0 + (self.n + 1) * dim_i
        
        P = np.zeros((total_dim, total_dim))
        
        # Boundary blocks
        P[0:dim_0, 0:dim_0] = self.B00
        P[0:dim_0, dim_0:dim_0+dim_i] = self.B01
        P[dim_0:dim_0+dim_i, 0:dim_0] = self.B10
        
        # Repeating blocks
        for i in range(1, self.n + 2):
            row_start = dim_0 + (i - 1) * dim_i
            row_end = row_start + dim_i
            
            if row_end > total_dim:
                break
            
            col_start = row_start
            col_end = col_start + dim_i
            
            if i == self.n + 1:
                P[row_start:row_end, col_start:col_end] = self.A1 + self.A2
            else:
                P[row_start:row_end, col_start:col_end] = self.A1
            
            if i > 1:
                col_start_below = dim_0 + (i - 2) * dim_i
                col_end_below = col_start_below + dim_i
                P[row_start:row_end, col_start_below:col_end_below] = self.A0
            
            if i < self.n + 1:
                col_start_above = dim_0 + i * dim_i
                col_end_above = col_start_above + dim_i
                if col_end_above <= total_dim:
                    P[row_start:row_end, col_start_above:col_end_above] = self.A2
        
        return P
    
    def get_dimensions(self):
        """Return matrix dimensions"""
        return {
            'r': self.r,
            'm': self.m,
            'k': self.k,
            'n': self.n,
            'B00': self.B00.shape,
            'B01': self.B01.shape,
            'B10': self.B10.shape,
            'A0': self.A0.shape,
            'A1': self.A1.shape,
            'A2': self.A2.shape,
            'total_states': self.r + (self.n + 1) * (self.m + self.k) * self.r
        }