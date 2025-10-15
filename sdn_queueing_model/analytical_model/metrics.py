import numpy as np

class PerformanceMetrics:
    """
    Calculate performance metrics for the SDN switch queueing model
    Following Section 4.2 of the paper
    """
    def __init__(self, matrices, solver, dmap, ph_ingress, ph_egress):
        """
        Parameters:
        -----------
        matrices : TransitionMatrices
            Transition matrices object
        solver : MatrixGeometricSolver
            Solved steady-state probabilities
        dmap : DMAP
            Arrival process
        ph_ingress : PhaseType
            Ingress processing distribution
        ph_egress : PhaseType
            Egress processing distribution
        """
        self.matrices = matrices
        self.solver = solver
        self.dmap = dmap
        self.ph_ingress = ph_ingress
        self.ph_egress = ph_egress
        
        # Extract dimensions and parameters
        self.r = matrices.r
        self.m = matrices.m
        self.k = matrices.k
        self.n = matrices.n
        self.params = matrices.params
        
        # Extract steady-state probabilities
        if solver.pi is None:
            raise ValueError("Solver must be run before computing metrics")
        
        self.pi = solver.pi
        self.pi_0 = solver.pi_0
        self.pi_levels = solver.pi_levels
        
        # Extract service rates and probabilities
        self.mu1 = ph_ingress.mu
        self.mu2 = ph_egress.mu
        self.lambda_rate = dmap.lambda_rate
        
        # Extract action probabilities
        self.alpha1 = matrices.alpha1
        self.alpha2 = matrices.alpha2
        self.alpha3 = matrices.alpha3
        self.gamma1 = matrices.gamma1
        self.gamma2 = matrices.gamma2
        self.gamma3 = matrices.gamma3
        self.omega1 = matrices.omega1
        self.omega2 = matrices.omega2
        self.eta1 = matrices.eta1
        self.eta2 = matrices.eta2
        self.eta3 = matrices.eta3
        
        print("✓ Performance Metrics initialized")
    
    def _reshape_pi_level(self, pi_level):
        """
        Reshape π_i into a matrix for easier indexing
        pi_level is (m+k)*r dimensional
        Reshape to ((m+k), r) for indexing by phase and arrival state
        """
        return pi_level.reshape(self.m + self.k, self.r)
    
    def mean_system_length(self):
        """
        Mean number of packets in the system (L)
        L = sum_{i=1}^{n+1} sum_{j1,j2,j3} (π_{i,j1,0,j3} + π_{i,0,j2,j3}) * i
        """
        L = 0.0
        for i in range(1, self.n + 2):
            # Sum all probabilities at level i and multiply by i
            pi_i = self.pi_levels[i-1]
            L += np.sum(pi_i) * i
        
        return L
    
    def mean_queue_length(self):
        """
        Mean number of packets in the queue (L_q)
        L_q = sum_{i=2}^{n+1} sum_{j1,j2,j3} (π_{i,j1,0,j3} + π_{i,0,j2,j3}) * (i-1)
        """
        L_q = 0.0
        for i in range(2, self.n + 2):
            # Sum all probabilities at level i and multiply by (i-1)
            pi_i = self.pi_levels[i-1]
            L_q += np.sum(pi_i) * (i - 1)
        
        return L_q
    
    def blocking_probability(self):
        """
        Blocking probability (P_b)
        P_b = P_{n+1} = sum of all probabilities at level n+1
        """
        P_b = np.sum(self.pi_levels[-1])
        return P_b
    
    def empty_probability(self):
        """
        Probability system is empty (P_0)
        """
        P_0 = np.sum(self.pi_0)
        return P_0
    
    def server_utilization(self):
        """
        Server utilization (U)
        U = 1 - P_0
        """
        return 1.0 - self.empty_probability()
    
    def packet_out_probability(self):
        """
        Probability packet exits the switch (P_o)
        P_o = α3*μ1*(e*S1) * sum_{i,j1,j3} π_{i,j1,0,j3} + 
              ω2*μ2*(e*E1) * sum_{i,j2,j3} π_{i,0,j2,j3}
        """
        S1 = self.ph_ingress.S1.flatten()
        E1 = self.ph_egress.S1.flatten()
        
        e_S1 = np.sum(S1)  # e^T * S1
        e_E1 = np.sum(E1)  # e^T * E1
        
        # Sum probabilities in ingress processing
        sum_ingress = 0.0
        for i in range(1, self.n + 2):
            pi_i_reshaped = self._reshape_pi_level(self.pi_levels[i-1])
            # First m rows are ingress
            sum_ingress += np.sum(pi_i_reshaped[:self.m, :])
        
        # Sum probabilities in egress processing
        sum_egress = 0.0
        for i in range(1, self.n + 2):
            pi_i_reshaped = self._reshape_pi_level(self.pi_levels[i-1])
            # Last k rows are egress
            sum_egress += np.sum(pi_i_reshaped[self.m:, :])
        
        P_o = (self.alpha3 * self.mu1 * e_S1 * sum_ingress + 
               self.omega2 * self.mu2 * e_E1 * sum_egress)
        
        return P_o
    
    def packet_drop_probability(self):
        """
        Probability packet is dropped (P_d)
        P_d = γ2*μ1*(e*S0) * sum_{i,j1,j3} π_{i,j1,0,j3} + 
              η2*μ2*(e*E0) * sum_{i,j2,j3} π_{i,0,j2,j3}
        """
        S0 = self.ph_ingress.S0.flatten()
        E0 = self.ph_egress.S0.flatten()
        
        e_S0 = np.sum(S0)  # e^T * S0
        e_E0 = np.sum(E0)  # e^T * E0
        
        # Sum probabilities in ingress processing
        sum_ingress = 0.0
        for i in range(1, self.n + 2):
            pi_i_reshaped = self._reshape_pi_level(self.pi_levels[i-1])
            sum_ingress += np.sum(pi_i_reshaped[:self.m, :])
        
        # Sum probabilities in egress processing
        sum_egress = 0.0
        for i in range(1, self.n + 2):
            pi_i_reshaped = self._reshape_pi_level(self.pi_levels[i-1])
            sum_egress += np.sum(pi_i_reshaped[self.m:, :])
        
        P_d = (self.gamma2 * self.mu1 * e_S0 * sum_ingress + 
               self.eta2 * self.mu2 * e_E0 * sum_egress)
        
        return P_d
    
    def packet_controller_probability(self):
        """
        Probability packet is sent to controller (P_c)
        P_c = γ3*μ1*(e*S0) * sum_{i,j1,j3} π_{i,j1,0,j3} + 
              η3*μ2*(e*E0) * sum_{i,j2,j3} π_{i,0,j2,j3}
        """
        S0 = self.ph_ingress.S0.flatten()
        E0 = self.ph_egress.S0.flatten()
        
        e_S0 = np.sum(S0)
        e_E0 = np.sum(E0)
        
        # Sum probabilities in ingress processing
        sum_ingress = 0.0
        for i in range(1, self.n + 2):
            pi_i_reshaped = self._reshape_pi_level(self.pi_levels[i-1])
            sum_ingress += np.sum(pi_i_reshaped[:self.m, :])
        
        # Sum probabilities in egress processing
        sum_egress = 0.0
        for i in range(1, self.n + 2):
            pi_i_reshaped = self._reshape_pi_level(self.pi_levels[i-1])
            sum_egress += np.sum(pi_i_reshaped[self.m:, :])
        
        P_c = (self.gamma3 * self.mu1 * e_S0 * sum_ingress + 
               self.eta3 * self.mu2 * e_E0 * sum_egress)
        
        return P_c
    
    def throughput(self):
        """
        Throughput (Th)
        Th = (α3*μ1 + ω2*μ2) * (1 - P_0)
        """
        P_0 = self.empty_probability()
        Th = (self.alpha3 * self.mu1 + self.omega2 * self.mu2) * (1 - P_0)
        return Th
    
    def mean_delay(self):
        """
        Mean delay (D)
        D = L / Throughput
        """
        L = self.mean_system_length()
        Th = self.throughput()
        
        if Th > 0:
            return L / Th
        else:
            return float('inf')
    
    def mean_response_time(self):
        """
        Mean response time (R)
        R = L / (λ * (1 - P_blocking))
        Using Little's Law
        """
        L = self.mean_system_length()
        P_b = self.blocking_probability()
        effective_arrival_rate = self.lambda_rate * (1 - P_b)
        
        if effective_arrival_rate > 0:
            return L / effective_arrival_rate
        else:
            return float('inf')
    
    def mean_waiting_time(self):
        """
        Mean waiting time (W)
        W = L_q / (λ * (1 - P_blocking))
        """
        L_q = self.mean_queue_length()
        P_b = self.blocking_probability()
        effective_arrival_rate = self.lambda_rate * (1 - P_b)
        
        if effective_arrival_rate > 0:
            return L_q / effective_arrival_rate
        else:
            return float('inf')
    
    def get_all_metrics(self):
        """
        Calculate and return all performance metrics
        """
        metrics = {
            # Basic probabilities
            'P_0': self.empty_probability(),
            'P_blocking': self.blocking_probability(),
            'utilization': self.server_utilization(),
            
            # Queue metrics
            'L': self.mean_system_length(),
            'L_q': self.mean_queue_length(),
            
            # Action probabilities
            'P_out': self.packet_out_probability(),
            'P_drop': self.packet_drop_probability(),
            'P_controller': self.packet_controller_probability(),
            
            # Performance metrics
            'throughput': self.throughput(),
            'delay': self.mean_delay(),
            'response_time': self.mean_response_time(),
            'waiting_time': self.mean_waiting_time(),
            
            # System parameters
            'lambda': self.lambda_rate,
            'mu1': self.mu1,
            'mu2': self.mu2,
            'buffer_size': self.n
        }
        
        return metrics
    
    def print_metrics(self):
        """
        Print all performance metrics in a formatted way
        """
        metrics = self.get_all_metrics()
        
        print("\n" + "="*60)
        print("PERFORMANCE METRICS")
        print("="*60)
        
        print("\n📊 System Parameters:")
        print(f"  Arrival rate (λ):        {metrics['lambda']:.4f}")
        print(f"  Ingress service rate:    {metrics['mu1']:.4f}")
        print(f"  Egress service rate:     {metrics['mu2']:.4f}")
        print(f"  Buffer size (n):         {metrics['buffer_size']}")
        
        print("\n📈 Probabilities:")
        print(f"  Empty (P_0):             {metrics['P_0']:.6f}")
        print(f"  Blocking (P_b):          {metrics['P_blocking']:.6f}")
        print(f"  Utilization:             {metrics['utilization']:.6f}")
        
        print("\n📤 Packet Actions:")
        print(f"  Output (P_out):          {metrics['P_out']:.6f}")
        print(f"  Drop (P_drop):           {metrics['P_drop']:.6f}")
        print(f"  To Controller (P_c):     {metrics['P_controller']:.6f}")
        print(f"  Total:                   {metrics['P_out'] + metrics['P_drop'] + metrics['P_controller']:.6f}")
        
        print("\n⏱️  Performance:")
        print(f"  Throughput:              {metrics['throughput']:.6f}")
        print(f"  Mean system length (L):  {metrics['L']:.6f}")
        print(f"  Mean queue length (L_q): {metrics['L_q']:.6f}")
        print(f"  Mean delay:              {metrics['delay']:.6f}")
        print(f"  Mean response time:      {metrics['response_time']:.6f}")
        print(f"  Mean waiting time:       {metrics['waiting_time']:.6f}")
        
        print("\n" + "="*60)