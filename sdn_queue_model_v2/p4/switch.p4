/* Main P4 switch program
 * Implements 3 ingress tables (I1, I2, I3) and 3 egress tables (E1, E2, E3)
 * Based on MAP/PH/1/n queueing model from the paper
 */

#include <core.p4>
#include <v1model.p4>
#include "includes/headers.p4"

/*************************************************************************
*********************** P A R S E R  ***********************************
*************************************************************************/

parser MyParser(packet_in packet,
                out headers_t hdr,
                inout metadata_t meta,
                inout standard_metadata_t standard_metadata) {

    state start {
        meta.ingress_port = standard_metadata.ingress_port;
        meta.ingress_timestamp = standard_metadata.ingress_global_timestamp;
        meta.current_table = 0;
        meta.processing_phase = 0; // Start in ingress
        meta.egress_flag = 0;
        meta.table_hit = 0;
        meta.table_action = 0;
        
        transition parse_ethernet;
    }

    state parse_ethernet {
        packet.extract(hdr.ethernet);
        transition select(hdr.ethernet.etherType) {
            ETHERTYPE_IPV4: parse_ipv4;
            default: accept;
        }
    }

    state parse_ipv4 {
        packet.extract(hdr.ipv4);
        transition select(hdr.ipv4.protocol) {
            IPPROTO_ICMP: parse_icmp;
            default: accept;
        }
    }

    state parse_icmp {
        packet.extract(hdr.icmp);
        transition accept;
    }
}

/*************************************************************************
************   C H E C K S U M    V E R I F I C A T I O N   *************
*************************************************************************/

control MyVerifyChecksum(inout headers_t hdr, inout metadata_t meta) {
    apply { }
}

/*************************************************************************
**************  I N G R E S S   P R O C E S S I N G   *******************
*************************************************************************/

control MyIngress(inout headers_t hdr,
                  inout metadata_t meta,
                  inout standard_metadata_t standard_metadata) {

    /* Counters for performance metrics */
    counter(1024, CounterType.packets) ingress_table1_hits;
    counter(1024, CounterType.packets) ingress_table1_misses;
    counter(1024, CounterType.packets) ingress_table2_hits;
    counter(1024, CounterType.packets) ingress_table2_misses;
    counter(1024, CounterType.packets) ingress_table3_hits;
    counter(1024, CounterType.packets) ingress_table3_misses;
    
    counter(1, CounterType.packets) action_alpha1; // Forward to next ingress table
    counter(1, CounterType.packets) action_alpha2; // Forward to egress
    counter(1, CounterType.packets) action_alpha3; // Output from switch
    counter(1, CounterType.packets) action_gamma1; // Miss: to next table
    counter(1, CounterType.packets) action_gamma2; // Miss: drop
    counter(1, CounterType.packets) action_gamma3; // Miss: to controller

    /* Actions for Ingress Table 1 (I1) */
    
    // Table hit actions
    action i1_forward_to_i2() {
        meta.current_table = 2;
        meta.table_hit = 1;
        meta.table_action = ACTION_FORWARD_NEXT_TABLE;
        action_alpha1.count(0);
        ingress_table1_hits.count((bit<32>)standard_metadata.ingress_port);
    }

    action i1_forward_to_egress() {
        meta.egress_flag = 1;
        meta.table_hit = 1;
        meta.table_action = ACTION_FORWARD_TO_EGRESS;
        action_alpha2.count(0);
        ingress_table1_hits.count((bit<32>)standard_metadata.ingress_port);
    }

    action i1_forward_to_port(bit<9> port) {
        standard_metadata.egress_spec = port;
        meta.table_hit = 1;
        meta.table_action = ACTION_FORWARD_TO_PORT;
        action_alpha3.count(0);
        ingress_table1_hits.count((bit<32>)standard_metadata.ingress_port);
    }

    // Table miss actions
    action i1_miss_forward_to_i2() {
        meta.current_table = 2;
        meta.table_hit = 0;
        meta.table_action = ACTION_FORWARD_NEXT_TABLE;
        action_gamma1.count(0);
        ingress_table1_misses.count((bit<32>)standard_metadata.ingress_port);
    }

    action i1_miss_drop() {
        mark_to_drop(standard_metadata);
        meta.table_hit = 0;
        meta.table_action = ACTION_DROP;
        action_gamma2.count(0);
        ingress_table1_misses.count((bit<32>)standard_metadata.ingress_port);
    }

    action i1_miss_to_controller() {
        standard_metadata.egress_spec = CPU_PORT;
        meta.table_hit = 0;
        meta.table_action = ACTION_TO_CONTROLLER;
        action_gamma3.count(0);
        ingress_table1_misses.count((bit<32>)standard_metadata.ingress_port);
    }

    /* Ingress Table 1 */
    table ingress_table_1 {
        key = {
            hdr.ethernet.dstAddr: exact;
            hdr.ethernet.srcAddr: exact;
        }
        actions = {
            i1_forward_to_i2;
            i1_forward_to_egress;
            i1_forward_to_port;
            i1_miss_forward_to_i2;
            i1_miss_drop;
            i1_miss_to_controller;
            NoAction;
        }
        size = 1024;
        default_action = i1_miss_to_controller(); // Default table miss behavior
    }

    /* Actions for Ingress Table 2 (I2) - similar structure */
    
    action i2_forward_to_i3() {
        meta.current_table = 3;
        meta.table_hit = 1;
        meta.table_action = ACTION_FORWARD_NEXT_TABLE;
        action_alpha1.count(0);
        ingress_table2_hits.count((bit<32>)standard_metadata.ingress_port);
    }

    action i2_forward_to_egress() {
        meta.egress_flag = 1;
        meta.table_hit = 1;
        meta.table_action = ACTION_FORWARD_TO_EGRESS;
        action_alpha2.count(0);
        ingress_table2_hits.count((bit<32>)standard_metadata.ingress_port);
    }

    action i2_forward_to_port(bit<9> port) {
        standard_metadata.egress_spec = port;
        meta.table_hit = 1;
        meta.table_action = ACTION_FORWARD_TO_PORT;
        action_alpha3.count(0);
        ingress_table2_hits.count((bit<32>)standard_metadata.ingress_port);
    }

    action i2_miss_forward_to_i3() {
        meta.current_table = 3;
        meta.table_hit = 0;
        meta.table_action = ACTION_FORWARD_NEXT_TABLE;
        action_gamma1.count(0);
        ingress_table2_misses.count((bit<32>)standard_metadata.ingress_port);
    }

    action i2_miss_drop() {
        mark_to_drop(standard_metadata);
        meta.table_hit = 0;
        meta.table_action = ACTION_DROP;
        action_gamma2.count(0);
        ingress_table2_misses.count((bit<32>)standard_metadata.ingress_port);
    }

    action i2_miss_to_controller() {
        standard_metadata.egress_spec = CPU_PORT;
        meta.table_hit = 0;
        meta.table_action = ACTION_TO_CONTROLLER;
        action_gamma3.count(0);
        ingress_table2_misses.count((bit<32>)standard_metadata.ingress_port);
    }

    /* Ingress Table 2 */
    table ingress_table_2 {
        key = {
            hdr.ethernet.dstAddr: exact;
            hdr.ipv4.dstAddr: exact;
        }
        actions = {
            i2_forward_to_i3;
            i2_forward_to_egress;
            i2_forward_to_port;
            i2_miss_forward_to_i3;
            i2_miss_drop;
            i2_miss_to_controller;
            NoAction;
        }
        size = 1024;
        default_action = i2_miss_to_controller();
    }

    /* Actions for Ingress Table 3 (I3) - last ingress table */
    
    action i3_forward_to_egress() {
        meta.egress_flag = 1;
        meta.table_hit = 1;
        meta.table_action = ACTION_FORWARD_TO_EGRESS;
        action_alpha2.count(0);
        ingress_table3_hits.count((bit<32>)standard_metadata.ingress_port);
    }

    action i3_forward_to_port(bit<9> port) {
        standard_metadata.egress_spec = port;
        meta.table_hit = 1;
        meta.table_action = ACTION_FORWARD_TO_PORT;
        action_alpha3.count(0);
        ingress_table3_hits.count((bit<32>)standard_metadata.ingress_port);
    }

    action i3_miss_drop() {
        mark_to_drop(standard_metadata);
        meta.table_hit = 0;
        meta.table_action = ACTION_DROP;
        action_gamma2.count(0);
        ingress_table3_misses.count((bit<32>)standard_metadata.ingress_port);
    }

    action i3_miss_to_controller() {
        standard_metadata.egress_spec = CPU_PORT;
        meta.table_hit = 0;
        meta.table_action = ACTION_TO_CONTROLLER;
        action_gamma3.count(0);
        ingress_table3_misses.count((bit<32>)standard_metadata.ingress_port);
    }

    /* Ingress Table 3 - Last ingress table, no forward to next table option */
    table ingress_table_3 {
        key = {
            hdr.ethernet.dstAddr: exact;
            hdr.ipv4.dstAddr: exact;
            hdr.ipv4.protocol: exact;
        }
        actions = {
            i3_forward_to_egress;
            i3_forward_to_port;
            i3_miss_drop;
            i3_miss_to_controller;
            NoAction;
        }
        size = 1024;
        default_action = i3_miss_to_controller();
    }

    /* Apply ingress processing */
    apply {
        if (hdr.ethernet.isValid()) {
            meta.current_table = 1;
            
            // Process through Ingress Table 1
            if (ingress_table_1.apply().hit) {
                // Table hit - action already executed
                if (meta.egress_flag == 1) {
                    // Packet marked for egress processing
                    return;
                } else if (meta.table_action == ACTION_FORWARD_TO_PORT) {
                    // Packet forwarded directly
                    return;
                }
            }
            
            // Continue to Table 2 if current_table == 2
            if (meta.current_table == 2) {
                if (ingress_table_2.apply().hit) {
                    if (meta.egress_flag == 1 || meta.table_action == ACTION_FORWARD_TO_PORT) {
                        return;
                    }
                }
            }
            
            // Continue to Table 3 if current_table == 3
            if (meta.current_table == 3) {
                ingress_table_3.apply();
            }
        }
    }
}

/*************************************************************************
****************  E G R E S S   P R O C E S S I N G   *******************
*************************************************************************/

control MyEgress(inout headers_t hdr,
                 inout metadata_t meta,
                 inout standard_metadata_t standard_metadata) {

    /* Counters for egress tables */
    counter(1024, CounterType.packets) egress_table1_hits;
    counter(1024, CounterType.packets) egress_table1_misses;
    counter(1024, CounterType.packets) egress_table2_hits;
    counter(1024, CounterType.packets) egress_table2_misses;
    counter(1024, CounterType.packets) egress_table3_hits;
    counter(1024, CounterType.packets) egress_table3_misses;
    
    counter(1, CounterType.packets) action_omega1; // Forward to next egress table
    counter(1, CounterType.packets) action_omega2; // Output from switch
    counter(1, CounterType.packets) action_eta1;   // Miss: to next table
    counter(1, CounterType.packets) action_eta2;   // Miss: drop
    counter(1, CounterType.packets) action_eta3;   // Miss: to controller

    /* Actions for Egress Table 1 (E1) */
    
    action e1_forward_to_e2() {
        meta.current_table = 5;
        meta.table_hit = 1;
        meta.table_action = ACTION_FORWARD_NEXT_TABLE;
        action_omega1.count(0);
        egress_table1_hits.count((bit<32>)standard_metadata.egress_port);
    }

    action e1_forward_to_port(bit<9> port) {
        standard_metadata.egress_spec = port;
        meta.table_hit = 1;
        meta.table_action = ACTION_FORWARD_TO_PORT;
        action_omega2.count(0);
        egress_table1_hits.count((bit<32>)standard_metadata.egress_port);
    }

    action e1_miss_forward_to_e2() {
        meta.current_table = 5;
        meta.table_hit = 0;
        meta.table_action = ACTION_FORWARD_NEXT_TABLE;
        action_eta1.count(0);
        egress_table1_misses.count((bit<32>)standard_metadata.egress_port);
    }

    action e1_miss_drop() {
        mark_to_drop(standard_metadata);
        meta.table_hit = 0;
        meta.table_action = ACTION_DROP;
        action_eta2.count(0);
        egress_table1_misses.count((bit<32>)standard_metadata.egress_port);
    }

    action e1_miss_to_controller() {
        standard_metadata.egress_spec = CPU_PORT;
        meta.table_hit = 0;
        meta.table_action = ACTION_TO_CONTROLLER;
        action_eta3.count(0);
        egress_table1_misses.count((bit<32>)standard_metadata.egress_port);
    }

    /* Egress Table 1 */
    table egress_table_1 {
        key = {
            hdr.ethernet.dstAddr: exact;
        }
        actions = {
            e1_forward_to_e2;
            e1_forward_to_port;
            e1_miss_forward_to_e2;
            e1_miss_drop;
            e1_miss_to_controller;
            NoAction;
        }
        size = 1024;
        default_action = e1_miss_to_controller();
    }

    /* Actions for Egress Table 2 (E2) */
    
    action e2_forward_to_e3() {
        meta.current_table = 6;
        meta.table_hit = 1;
        meta.table_action = ACTION_FORWARD_NEXT_TABLE;
        action_omega1.count(0);
        egress_table2_hits.count((bit<32>)standard_metadata.egress_port);
    }

    action e2_forward_to_port(bit<9> port) {
        standard_metadata.egress_spec = port;
        meta.table_hit = 1;
        meta.table_action = ACTION_FORWARD_TO_PORT;
        action_omega2.count(0);
        egress_table2_hits.count((bit<32>)standard_metadata.egress_port);
    }

    action e2_miss_forward_to_e3() {
        meta.current_table = 6;
        meta.table_hit = 0;
        meta.table_action = ACTION_FORWARD_NEXT_TABLE;
        action_eta1.count(0);
        egress_table2_misses.count((bit<32>)standard_metadata.egress_port);
    }

    action e2_miss_drop() {
        mark_to_drop(standard_metadata);
        meta.table_hit = 0;
        meta.table_action = ACTION_DROP;
        action_eta2.count(0);
        egress_table2_misses.count((bit<32>)standard_metadata.egress_port);
    }

    action e2_miss_to_controller() {
        standard_metadata.egress_spec = CPU_PORT;
        meta.table_hit = 0;
        meta.table_action = ACTION_TO_CONTROLLER;
        action_eta3.count(0);
        egress_table2_misses.count((bit<32>)standard_metadata.egress_port);
    }

    /* Egress Table 2 */
    table egress_table_2 {
        key = {
            hdr.ethernet.dstAddr: exact;
            hdr.ipv4.dstAddr: exact;
        }
        actions = {
            e2_forward_to_e3;
            e2_forward_to_port;
            e2_miss_forward_to_e3;
            e2_miss_drop;
            e2_miss_to_controller;
            NoAction;
        }
        size = 1024;
        default_action = e2_miss_to_controller();
    }

    /* Actions for Egress Table 3 (E3) - last egress table */
    
    action e3_forward_to_port(bit<9> port) {
        standard_metadata.egress_spec = port;
        meta.table_hit = 1;
        meta.table_action = ACTION_FORWARD_TO_PORT;
        action_omega2.count(0);
        egress_table3_hits.count((bit<32>)standard_metadata.egress_port);
    }

    action e3_miss_drop() {
        mark_to_drop(standard_metadata);
        meta.table_hit = 0;
        meta.table_action = ACTION_DROP;
        action_eta2.count(0);
        egress_table3_misses.count((bit<32>)standard_metadata.egress_port);
    }

    action e3_miss_to_controller() {
        standard_metadata.egress_spec = CPU_PORT;
        meta.table_hit = 0;
        meta.table_action = ACTION_TO_CONTROLLER;
        action_eta3.count(0);
        egress_table3_misses.count((bit<32>)standard_metadata.egress_port);
    }

    /* Egress Table 3 - Last egress table */
    table egress_table_3 {
        key = {
            hdr.ethernet.dstAddr: exact;
            hdr.ipv4.dstAddr: exact;
            standard_metadata.egress_port: exact;
        }
        actions = {
            e3_forward_to_port;
            e3_miss_drop;
            e3_miss_to_controller;
            NoAction;
        }
        size = 1024;
        default_action = e3_miss_to_controller();
    }

    /* Apply egress processing */
    apply {
        if (meta.egress_flag == 1 && hdr.ethernet.isValid()) {
            meta.processing_phase = 1;
            meta.current_table = 4; // E1
            
            // Process through Egress Table 1
            if (egress_table_1.apply().hit) {
                if (meta.table_action == ACTION_FORWARD_TO_PORT) {
                    return;
                }
            }
            
            // Continue to E2 if current_table == 5
            if (meta.current_table == 5) {
                if (egress_table_2.apply().hit) {
                    if (meta.table_action == ACTION_FORWARD_TO_PORT) {
                        return;
                    }
                }
            }
            
            // Continue to E3 if current_table == 6
            if (meta.current_table == 6) {
                egress_table_3.apply();
            }
        }
    }
}

/*************************************************************************
*************   C H E C K S U M    C O M P U T A T I O N   **************
*************************************************************************/

control MyComputeChecksum(inout headers_t hdr, inout metadata_t meta) {
    apply {
        update_checksum(
            hdr.ipv4.isValid(),
            {
                hdr.ipv4.version,
                hdr.ipv4.ihl,
                hdr.ipv4.diffserv,
                hdr.ipv4.totalLen,
                hdr.ipv4.identification,
                hdr.ipv4.flags,
                hdr.ipv4.fragOffset,
                hdr.ipv4.ttl,
                hdr.ipv4.protocol,
                hdr.ipv4.srcAddr,
                hdr.ipv4.dstAddr
            },
            hdr.ipv4.hdrChecksum,
            HashAlgorithm.csum16
        );
    }
}

/*************************************************************************
***********************  D E P A R S E R  *******************************
*************************************************************************/

control MyDeparser(packet_out packet, in headers_t hdr) {
    apply {
        packet.emit(hdr.ethernet);
        packet.emit(hdr.ipv4);
        packet.emit(hdr.icmp);
    }
}

/*************************************************************************
***********************  S W I T C H  ***********************************
*************************************************************************/

V1Switch(
    MyParser(),
    MyVerifyChecksum(),
    MyIngress(),
    MyEgress(),
    MyComputeChecksum(),
    MyDeparser()
) main;