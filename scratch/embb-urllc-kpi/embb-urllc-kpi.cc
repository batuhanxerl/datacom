// EHB415E Data Communications - Group BOYY
// Multi-user 5G NR scenario: one gNB serving eMBB and URLLC users (downlink).
//
// What this program does
//   * Builds one NR cell (1 gNB) with nEmbb eMBB UEs and nUrllc URLLC UEs placed at
//     random positions around the gNB.
//   * eMBB  : UDP constant-bit-rate stream per UE, large packets (default 1500 B),
//             QoS flow 5QI 80 (Non-GBR low-latency eMBB).
//   * URLLC : UDP stream per UE, small packets (default 100 B) every urllcInterval,
//             or, with --urllcPoisson=true, Poisson arrivals with the same mean rate,
//             QoS flow 5QI 82 (Delay-critical GBR, discrete automation).
//   * The MAC scheduler is selectable: RR, PF or Qos (OFDMA or TDMA variants), or
//     Adaptive (our traffic-adaptive scheduler, OFDMA only, see
//     nr-mac-scheduler-ofdma-adaptive.h).
//   * Measures KPIs per UE and writes them to a CSV file (one row per UE):
//       throughput, mean / 95th / 99th percentile delay, jitter, packet loss,
//       and "reliability" = share of packets delivered within the URLLC deadline.
//
// Example:
//   ./ns3 run "embb-urllc-kpi --scheduler=PF --embbRateMbps=10 --nEmbb=6 --nUrllc=4"
//   ./ns3 run "embb-urllc-kpi --PrintHelp"

#include "ns3/antenna-module.h"
#include "ns3/applications-module.h"
#include "ns3/core-module.h"
#include "ns3/internet-module.h"
#include "ns3/mobility-module.h"
#include "ns3/nr-module.h"
#include "ns3/point-to-point-module.h"

#include "nr-mac-scheduler-ofdma-adaptive.h"

#include <iomanip>

#include <algorithm>
#include <fstream>
#include <map>
#include <vector>

using namespace ns3;

NS_LOG_COMPONENT_DEFINE("EmbbUrllcKpi");

// ---------------------------------------------------------------------------
// Simple per-UE statistics (filled by trace callbacks)
// ---------------------------------------------------------------------------
struct UeStats
{
    std::string type;           // "eMBB" or "URLLC"
    uint32_t ueId = 0;          // index of the UE
    double distance = 0;        // distance to gNB [m]
    uint64_t txPackets = 0;     // packets sent inside the measurement window
    uint64_t rxPackets = 0;     // of those, packets received
    uint64_t rxBytes = 0;       // received payload bytes
    std::vector<double> delays; // one-way delay of each received packet [ms]
};

std::vector<UeStats> g_stats;
Time g_measureStart;          // packets sent before this time are ignored (warm-up)

// Called each time a UDP client (on the remote host) sends a packet
void
TxTrace(uint32_t idx, Ptr<const Packet> p, const Address& from, const Address& to)
{
    if (Simulator::Now() >= g_measureStart)
    {
        g_stats[idx].txPackets++;
    }
}

// Called each time a UDP server (on a UE) receives a packet
void
RxTrace(uint32_t idx, Ptr<const Packet> p, const Address& from, const Address& to)
{
    Ptr<Packet> copy = p->Copy();
    SeqTsHeader seqTs;
    copy->RemoveHeader(seqTs);
    Time sentAt = seqTs.GetTs();
    if (sentAt < g_measureStart)
    {
        return; // sent during warm-up, do not count it
    }
    g_stats[idx].rxPackets++;
    g_stats[idx].rxBytes += p->GetSize();
    g_stats[idx].delays.push_back((Simulator::Now() - sentAt).GetSeconds() * 1000.0);
}

// URLLC source with Poisson arrivals: exponential inter-packet times with mean
// `interval`, same packet format as UdpClient (SeqTsHeader), so the receiver side
// and the delay measurement are unchanged.
class PoissonUdpSender : public Application
{
  public:
    void Setup(Address peer, uint32_t pktSize, Time meanInterval, int64_t stream, uint32_t idx)
    {
        m_peer = peer;
        m_size = pktSize;
        m_idx = idx;
        m_iat = CreateObjectWithAttributes<ExponentialRandomVariable>(
            "Mean", DoubleValue(meanInterval.GetSeconds()),
            "Stream", IntegerValue(stream));
    }

  private:
    void StartApplication() override
    {
        m_socket = Socket::CreateSocket(GetNode(), UdpSocketFactory::GetTypeId());
        m_socket->Bind();
        m_socket->Connect(m_peer);
        ScheduleNext();
    }

    void StopApplication() override
    {
        m_event.Cancel();
        if (m_socket)
        {
            m_socket->Close();
        }
    }

    void ScheduleNext()
    {
        m_event = Simulator::Schedule(Seconds(m_iat->GetValue()), &PoissonUdpSender::Send, this);
    }

    void Send();

    Ptr<Socket> m_socket;
    Address m_peer;
    uint32_t m_size = 100;
    uint32_t m_idx = 0;
    uint32_t m_seq = 0;
    Ptr<ExponentialRandomVariable> m_iat;
    EventId m_event;
};

void
PoissonUdpSender::Send()
{
    SeqTsHeader seqTs;
    seqTs.SetSeq(m_seq++);
    Ptr<Packet> p = Create<Packet>(m_size - seqTs.GetSerializedSize());
    p->AddHeader(seqTs);
    if (m_socket->Send(p) >= 0 && Simulator::Now() >= g_measureStart)
    {
        g_stats[m_idx].txPackets++;
    }
    ScheduleNext();
}

// Percentile of a vector (p between 0 and 100)
double
Percentile(std::vector<double> v, double p)
{
    if (v.empty())
    {
        return 0.0;
    }
    std::sort(v.begin(), v.end());
    size_t k = static_cast<size_t>(p / 100.0 * (v.size() - 1));
    return v[k];
}

// Optional per-transport-block trace (UE side, DL): one line per TB received in the
// measurement window: time, RNTI, TB size, MCS, number of RBs, symbols, redundancy version,
// corrupted flag, average SINR. Used to see HOW each scheduler spends the resources.
static std::ofstream g_tbTrace;

static void
TbTraceCallback(RxPacketTraceParams p)
{
    if (!g_tbTrace.is_open() || Simulator::Now() < g_measureStart)
    {
        return;
    }
    g_tbTrace << std::fixed << std::setprecision(6) << Simulator::Now().GetSeconds() << ","
              << p.m_rnti << "," << p.m_tbSize << "," << (uint32_t)p.m_mcs << ","
              << p.m_rbAssignedNum << "," << (uint32_t)p.m_numSym << "," << (uint32_t)p.m_rv << ","
              << (p.m_corrupt ? 1 : 0) << "," << std::setprecision(2) << 10 * std::log10(p.m_sinr)
              << "\n";
}

int
main(int argc, char* argv[])
{
    // ------------------------- Parameters --------------------------------
    // Network design
    uint32_t nEmbb = 6;             // number of eMBB UEs
    uint32_t nUrllc = 4;            // number of URLLC UEs
    double cellRadius = 100.0;      // UEs are placed between minDist and cellRadius [m]
    bool shadowing = false;         // 3GPP log-normal shadowing in the path loss
    double minDist = 20.0;
    double frequency = 3.5e9;       // carrier frequency (n78) [Hz]
    double bandwidth = 20e6;        // channel bandwidth [Hz]
    uint16_t numerology = 2;        // mu=2 -> 60 kHz SCS, 0.25 ms slot (low latency)
    double txPower = 43.0;          // gNB transmit power [dBm] (3GPP macro value)
    std::string scenario = "UMi";   // 3GPP propagation scenario
    std::string scheduler = "PF";   // RR, PF, Qos or Adaptive
    std::string schedLabel = "";    // name written in the CSV (default: scheduler)
    uint32_t adaptHighBytes = 1000; // Adaptive: URLLC queue that triggers priority [bytes]
    int64_t adaptLowBytes = -1;     // Adaptive: queue that ends priority (-1: high/2) [bytes]
    std::string adaptStatsFile = ""; // Adaptive: optional CSV with activation statistics
    std::string tbTraceFile = "";    // optional per-TB trace (see TbTraceCallback)
    uint32_t adaptWaitSlots = 4;    // Adaptive: waiting trigger [slots], 0 = off
    bool ofdma = true;              // OFDMA (true) or TDMA (false) scheduler family
    uint32_t rlcBufferBytes = 100000; // RLC buffer per bearer (packets dropped when full)
    double rlcReorderingMs = 5.0;   // RLC UM receiver reordering timer [ms] (5G-LENA default 100)

    // Traffic
    double embbRateMbps = 10.0;     // offered load per eMBB UE [Mbit/s]
    uint32_t embbPacketSize = 1500; // [bytes]
    uint32_t urllcPacketSize = 100; // [bytes]
    double urllcIntervalMs = 1.0;   // one URLLC packet every ... [ms]
    double urllcDeadlineMs = 2.0;   // delay target used for the reliability KPI [ms]
    bool urllcPoisson = false;      // true: Poisson URLLC arrivals (mean = urllcIntervalMs)
    double poissonStartS = 0.1;     // start of the Poisson URLLC sources [s] (warm-up only)

    // Simulation control
    double simTimeS = 2.0;          // total simulated time [s]
    double warmupS = 0.5;           // statistics start after this [s]
    double drainS = 0.1;            // apps stop this long before the end (let packets arrive)
    uint32_t seed = 1;              // RNG run number (repeat with different values)
    std::string outFile = "kpi-results.csv";
    std::string tag = "";           // free text written into the CSV (e.g. experiment name)

    CommandLine cmd(__FILE__);
    cmd.AddValue("nEmbb", "Number of eMBB UEs", nEmbb);
    cmd.AddValue("nUrllc", "Number of URLLC UEs", nUrllc);
    cmd.AddValue("cellRadius", "Max UE distance from gNB [m]", cellRadius);
    cmd.AddValue("shadowing", "Enable 3GPP shadowing in the path loss model", shadowing);
    cmd.AddValue("minDist", "Min UE distance from gNB [m]", minDist);
    cmd.AddValue("frequency", "Carrier frequency [Hz]", frequency);
    cmd.AddValue("bandwidth", "Channel bandwidth [Hz]", bandwidth);
    cmd.AddValue("numerology", "NR numerology (0..4)", numerology);
    cmd.AddValue("txPower", "gNB Tx power [dBm]", txPower);
    cmd.AddValue("scenario", "3GPP scenario: UMi, UMa, RMa, InH-OfficeOpen", scenario);
    cmd.AddValue("scheduler", "RR, PF, Qos or Adaptive", scheduler);
    cmd.AddValue("schedLabel", "Scheduler name written into the CSV", schedLabel);
    cmd.AddValue("adaptHigh", "Adaptive: URLLC queue size that triggers priority [B]", adaptHighBytes);
    cmd.AddValue("adaptLow", "Adaptive: URLLC queue size that ends priority [B], -1 = high/2", adaptLowBytes);
    cmd.AddValue("adaptWait", "Adaptive: slots without drain that trigger priority, 0 = off", adaptWaitSlots);
    cmd.AddValue("tbTraceFile", "CSV with one line per received DL transport block", tbTraceFile);
    cmd.AddValue("adaptStatsFile", "Adaptive: CSV for activation statistics (appended)", adaptStatsFile);
    cmd.AddValue("ofdma", "true: OFDMA scheduler, false: TDMA scheduler", ofdma);
    cmd.AddValue("rlcBufferBytes", "RLC UM Tx buffer size per bearer [bytes]", rlcBufferBytes);
    cmd.AddValue("rlcReorderingMs", "RLC UM reordering timer [ms] (5G-LENA default: 100)", rlcReorderingMs);
    cmd.AddValue("embbRateMbps", "Offered load per eMBB UE [Mbit/s]", embbRateMbps);
    cmd.AddValue("embbPacketSize", "eMBB packet size [bytes]", embbPacketSize);
    cmd.AddValue("urllcPacketSize", "URLLC packet size [bytes]", urllcPacketSize);
    cmd.AddValue("urllcIntervalMs", "URLLC inter-packet time [ms]", urllcIntervalMs);
    cmd.AddValue("urllcPoisson", "URLLC with Poisson arrivals (mean interval urllcIntervalMs)", urllcPoisson);
    cmd.AddValue("poissonStart", "Start time of the Poisson URLLC sources [s]", poissonStartS);
    cmd.AddValue("urllcDeadlineMs", "URLLC delay target for reliability KPI [ms]", urllcDeadlineMs);
    cmd.AddValue("simTime", "Simulation time [s]", simTimeS);
    cmd.AddValue("warmup", "Warm-up time excluded from KPIs [s]", warmupS);
    cmd.AddValue("seed", "RNG run number", seed);
    cmd.AddValue("outFile", "CSV file (rows are appended)", outFile);
    cmd.AddValue("tag", "Experiment label written into the CSV", tag);
    cmd.Parse(argc, argv);

    RngSeedManager::SetSeed(1);
    RngSeedManager::SetRun(seed);
    g_measureStart = Seconds(warmupS);
    if (schedLabel.empty())
    {
        schedLabel = scheduler;
    }
    uint32_t adaptLow = adaptLowBytes < 0 ? adaptHighBytes / 2 : static_cast<uint32_t>(adaptLowBytes);

    Config::SetDefault("ns3::NrRlcUm::MaxTxBufferSize", UintegerValue(rlcBufferBytes));
    // With the 100 ms default, one HARQ-lost PDU holds every later packet of that UE at the
    // receiver for up to 100 ms (in-order delivery). That is far above any URLLC budget and
    // produced artificial 90-200 ms p99 tails, so a short, URLLC-friendly value is used.
    Config::SetDefault("ns3::NrRlcUm::ReorderingTimer", TimeValue(Seconds(rlcReorderingMs / 1000.0)));

    // ------------------------- Nodes and positions -----------------------
    NodeContainer gnbNodes;
    gnbNodes.Create(1);
    NodeContainer embbUes;
    embbUes.Create(nEmbb);
    NodeContainer urllcUes;
    urllcUes.Create(nUrllc);
    NodeContainer allUes;
    allUes.Add(embbUes);
    allUes.Add(urllcUes);

    MobilityHelper gnbMobility;
    Ptr<ListPositionAllocator> gnbPos = CreateObject<ListPositionAllocator>();
    gnbPos->Add(Vector(0.0, 0.0, 10.0)); // gNB at the origin, 10 m high
    gnbMobility.SetPositionAllocator(gnbPos);
    gnbMobility.SetMobilityModel("ns3::ConstantPositionMobilityModel");
    gnbMobility.Install(gnbNodes);

    // UEs: uniformly random distance in [minDist, cellRadius], random angle, 1.5 m high
    Ptr<UniformRandomVariable> rho = CreateObject<UniformRandomVariable>();
    rho->SetAttribute("Min", DoubleValue(minDist));
    rho->SetAttribute("Max", DoubleValue(cellRadius));
    Ptr<UniformRandomVariable> theta = CreateObject<UniformRandomVariable>();
    theta->SetAttribute("Min", DoubleValue(0.0));
    theta->SetAttribute("Max", DoubleValue(2 * M_PI));
    Ptr<ListPositionAllocator> uePos = CreateObject<ListPositionAllocator>();
    for (uint32_t i = 0; i < allUes.GetN(); ++i)
    {
        double r = rho->GetValue();
        double a = theta->GetValue();
        uePos->Add(Vector(r * std::cos(a), r * std::sin(a), 1.5));
    }
    MobilityHelper ueMobility;
    ueMobility.SetPositionAllocator(uePos);
    ueMobility.SetMobilityModel("ns3::ConstantPositionMobilityModel");
    ueMobility.Install(allUes);

    // ------------------------- NR configuration --------------------------
    Ptr<NrPointToPointEpcHelper> epcHelper = CreateObject<NrPointToPointEpcHelper>();
    Ptr<IdealBeamformingHelper> bfHelper = CreateObject<IdealBeamformingHelper>();
    Ptr<NrHelper> nrHelper = CreateObject<NrHelper>();
    nrHelper->SetBeamformingHelper(bfHelper);
    nrHelper->SetEpcHelper(epcHelper);
    epcHelper->SetAttribute("S1uLinkDelay", TimeValue(MilliSeconds(0)));

    // Scheduler, e.g. ns3::NrMacSchedulerOfdmaPF
    std::string schedName =
        std::string("ns3::NrMacScheduler") + (ofdma ? "Ofdma" : "Tdma") + scheduler;
    if (scheduler == "Adaptive")
    {
        NS_ABORT_MSG_IF(!ofdma, "The Adaptive scheduler exists only in the OFDMA variant");
        nrHelper->SetSchedulerTypeId(NrMacSchedulerOfdmaAdaptive::GetTypeId());
        nrHelper->SetSchedulerAttribute("HighThresholdBytes", UintegerValue(adaptHighBytes));
        nrHelper->SetSchedulerAttribute("LowThresholdBytes", UintegerValue(adaptLow));
        nrHelper->SetSchedulerAttribute("MaxWaitSlots", UintegerValue(adaptWaitSlots));
        NrMacSchedulerOfdmaAdaptive::SetStatsStart(g_measureStart);
    }
    else
    {
        nrHelper->SetSchedulerTypeId(TypeId::LookupByName(schedName));
    }
    if (scheduler == "Qos")
    {
        // QoS-aware scheduling also between logical channels of the same UE
        nrHelper->SetSchedulerAttribute("SchedLcAlgorithmType",
                                        TypeIdValue(NrMacSchedulerLcQos::GetTypeId()));
    }

    // Link adaptation with the error model (MCS table 2: up to 256-QAM)
    nrHelper->SetDlErrorModel("ns3::NrEesmIrT2");
    nrHelper->SetUlErrorModel("ns3::NrEesmIrT2");
    nrHelper->SetGnbDlAmcAttribute("AmcModel", EnumValue(NrAmc::ErrorModel));
    nrHelper->SetGnbUlAmcAttribute("AmcModel", EnumValue(NrAmc::ErrorModel));

    // Single isotropic antenna at both sides: every UE shares the same beam, so the
    // scheduler really has to split resources among all users (true multi-user OFDMA).
    bfHelper->SetAttribute("BeamformingMethod", TypeIdValue(DirectPathBeamforming::GetTypeId()));
    nrHelper->SetUeAntennaAttribute("NumRows", UintegerValue(1));
    nrHelper->SetUeAntennaAttribute("NumColumns", UintegerValue(1));
    nrHelper->SetUeAntennaAttribute("AntennaElement",
                                    PointerValue(CreateObject<IsotropicAntennaModel>()));
    nrHelper->SetGnbAntennaAttribute("NumRows", UintegerValue(1));
    nrHelper->SetGnbAntennaAttribute("NumColumns", UintegerValue(1));
    nrHelper->SetGnbAntennaAttribute("AntennaElement",
                                     PointerValue(CreateObject<IsotropicAntennaModel>()));

    // Spectrum: 1 band, 1 component carrier, 1 bandwidth part
    CcBwpCreator ccBwpCreator;
    CcBwpCreator::SimpleOperationBandConf bandConf(frequency, bandwidth, 1);
    bandConf.m_numBwp = 1;
    OperationBandInfo band = ccBwpCreator.CreateOperationBandContiguousCc(bandConf);
    Ptr<NrChannelHelper> channelHelper = CreateObject<NrChannelHelper>();
    channelHelper->ConfigureFactories(scenario, "Default", "ThreeGpp");
    channelHelper->SetPathlossAttribute("ShadowingEnabled", BooleanValue(shadowing));
    channelHelper->AssignChannelsToBands({band});
    BandwidthPartInfoPtrVector allBwps = CcBwpCreator::GetAllBwps({band});

    // Install the NR stack
    NetDeviceContainer gnbDev = nrHelper->InstallGnbDevice(gnbNodes, allBwps);
    NetDeviceContainer embbDev = nrHelper->InstallUeDevice(embbUes, allBwps);
    NetDeviceContainer urllcDev = nrHelper->InstallUeDevice(urllcUes, allBwps);

    int64_t stream = 100;
    stream += nrHelper->AssignStreams(gnbDev, stream);
    stream += nrHelper->AssignStreams(embbDev, stream);
    stream += nrHelper->AssignStreams(urllcDev, stream);

    NrHelper::GetGnbPhy(gnbDev.Get(0), 0)->SetAttribute("Numerology", UintegerValue(numerology));
    NrHelper::GetGnbPhy(gnbDev.Get(0), 0)->SetAttribute("TxPower", DoubleValue(txPower));

    // ------------------------- IP and core network -----------------------
    auto [remoteHost, remoteHostAddr] = epcHelper->SetupRemoteHost("100Gb/s", 2500, Seconds(0));
    InternetStackHelper internet;
    internet.Install(allUes);
    Ipv4InterfaceContainer embbIp = epcHelper->AssignUeIpv4Address(embbDev);
    Ipv4InterfaceContainer urllcIp = epcHelper->AssignUeIpv4Address(urllcDev);
    nrHelper->AttachToClosestGnb(embbDev, gnbDev);
    nrHelper->AttachToClosestGnb(urllcDev, gnbDev);

    // ------------------------- Traffic -----------------------------------
    const uint16_t embbPort = 1234;
    const uint16_t urllcPort = 1235;
    Time appStart = MilliSeconds(100);
    Time appStop = Seconds(simTimeS - drainS);

    // QoS flows (5QI) and the packet filters that map traffic onto them
    NrQosFlow embbFlow(NrQosFlow::NGBR_LOW_LAT_EMBB); // 5QI 80
    Ptr<NrQosRule> embbRule = Create<NrQosRule>();
    NrQosRule::PacketFilter embbPf;
    embbPf.localPortStart = embbPort;
    embbPf.localPortEnd = embbPort;
    embbRule->Add(embbPf);

    double urllcRateBps = urllcPacketSize * 8.0 / (urllcIntervalMs / 1000.0);
    NrGbrQosInformation urllcGbr;
    urllcGbr.gbrDl = static_cast<uint64_t>(urllcRateBps);
    urllcGbr.mbrDl = static_cast<uint64_t>(urllcRateBps * 2);
    NrQosFlow urllcFlow(NrQosFlow::DGBR_DISCRETE_AUT_SMALL, urllcGbr); // 5QI 82
    Ptr<NrQosRule> urllcRule = Create<NrQosRule>();
    NrQosRule::PacketFilter urllcPf;
    urllcPf.localPortStart = urllcPort;
    urllcPf.localPortEnd = urllcPort;
    urllcRule->Add(urllcPf);

    double embbIntervalS = embbPacketSize * 8.0 / (embbRateMbps * 1e6);

    // Helper lambda: install one downlink UDP flow remoteHost -> UE and hook the traces
    auto installFlow = [&](Ptr<Node> ue,
                           Ptr<NetDevice> ueDev,
                           Ipv4Address ueAddr,
                           uint16_t port,
                           uint32_t pktSize,
                           Time interval,
                           const NrQosFlow& flow,
                           Ptr<NrQosRule> rule,
                           const std::string& type,
                           bool poisson = false) {
        uint32_t idx = g_stats.size();
        UeStats s;
        s.type = type;
        s.ueId = idx;
        s.distance = ue->GetObject<MobilityModel>()->GetDistanceFrom(
            gnbNodes.Get(0)->GetObject<MobilityModel>());
        g_stats.push_back(s);

        UdpServerHelper server(port);
        ApplicationContainer sApp = server.Install(ue);
        sApp.Start(appStart);
        sApp.Get(0)->TraceConnectWithoutContext("RxWithAddresses", MakeBoundCallback(&RxTrace, idx));

        if (poisson)
        {
            // explicit stream far above the ones used by the NR stack, so UE positions,
            // fading and errors stay the same as in the CBR runs of the same seed
            Ptr<PoissonUdpSender> app = CreateObject<PoissonUdpSender>();
            app->Setup(InetSocketAddress(ueAddr, port), pktSize, interval, 100000 + idx, idx);
            remoteHost->AddApplication(app);
            app->SetStartTime(Seconds(poissonStartS));
            app->SetStopTime(appStop);
        }
        else
        {
            UdpClientHelper client(ueAddr, port);
            client.SetAttribute("MaxPackets", UintegerValue(0)); // unlimited
            client.SetAttribute("PacketSize", UintegerValue(pktSize));
            client.SetAttribute("Interval", TimeValue(interval));
            ApplicationContainer cApp = client.Install(remoteHost);
            cApp.Start(appStart);
            cApp.Stop(appStop);
            cApp.Get(0)->TraceConnectWithoutContext("TxWithAddresses",
                                                    MakeBoundCallback(&TxTrace, idx));
        }

        nrHelper->ActivateDedicatedQosFlow(ueDev, flow, rule);
    };

    for (uint32_t i = 0; i < embbUes.GetN(); ++i)
    {
        installFlow(embbUes.Get(i), embbDev.Get(i), embbIp.GetAddress(i), embbPort,
                    embbPacketSize, Seconds(embbIntervalS), embbFlow, embbRule, "eMBB");
    }
    for (uint32_t i = 0; i < urllcUes.GetN(); ++i)
    {
        installFlow(urllcUes.Get(i), urllcDev.Get(i), urllcIp.GetAddress(i), urllcPort,
                    urllcPacketSize, Seconds(urllcIntervalMs / 1000.0), urllcFlow, urllcRule, "URLLC",
                    urllcPoisson);
    }

    // ------------------------- Run ---------------------------------------
    Simulator::Stop(Seconds(simTimeS));
    if (!tbTraceFile.empty())
    {
        g_tbTrace.open(tbTraceFile);
        g_tbTrace << "t,rnti,tbSize,mcs,rbs,nSym,rv,corrupt,sinrDb\n";
        Config::ConnectWithoutContext(
            "/NodeList/*/DeviceList/*/ComponentCarrierMapUe/*/NrUePhy/SpectrumPhy/RxPacketTraceUe",
            MakeCallback(&TbTraceCallback));
    }

    Simulator::Run();

    if (!tbTraceFile.empty())
    {
        // RNTI -> user type and distance, so the trace can be split into eMBB and URLLC
        g_tbTrace.close();
        std::ofstream mf(tbTraceFile + ".map");
        mf << "rnti,type,ueIndex\n";
        for (uint32_t i = 0; i < embbDev.GetN(); ++i)
        {
            auto d = DynamicCast<NrUeNetDevice>(embbDev.Get(i));
            mf << d->GetRrc()->GetRnti() << ",eMBB," << i << "\n";
        }
        for (uint32_t i = 0; i < urllcDev.GetN(); ++i)
        {
            auto d = DynamicCast<NrUeNetDevice>(urllcDev.Get(i));
            mf << d->GetRrc()->GetRnti() << ",URLLC," << i << "\n";
        }
    }

    // ------------------------- KPIs --------------------------------------
    double window = (appStop - g_measureStart).GetSeconds();
    bool writeHeader = !std::ifstream(outFile).good();
    std::ofstream csv(outFile, std::ios::app);
    if (writeHeader)
    {
        csv << "tag,scheduler,ofdma,embbRateMbps,urllcIntervalMs,nEmbb,nUrllc,seed,"
               "ueId,type,distance_m,txPkts,rxPkts,lossPct,thrMbps,"
               "meanDelayMs,p95DelayMs,p99DelayMs,maxDelayMs,jitterMs,reliabilityPct\n";
    }

    std::cout << "Scheduler " << schedName << ", eMBB load " << embbRateMbps
              << " Mbps/UE, URLLC every " << urllcIntervalMs << " ms"
              << (urllcPoisson ? " (Poisson)" : "") << "\n";
    for (const auto& s : g_stats)
    {
        double loss = s.txPackets ? 100.0 * (s.txPackets - s.rxPackets) / s.txPackets : 0.0;
        double thr = s.rxBytes * 8.0 / window / 1e6;
        double mean = 0, jitter = 0;
        uint64_t inDeadline = 0;
        for (size_t k = 0; k < s.delays.size(); ++k)
        {
            mean += s.delays[k];
            if (k > 0)
            {
                jitter += std::abs(s.delays[k] - s.delays[k - 1]);
            }
            if (s.delays[k] <= urllcDeadlineMs)
            {
                inDeadline++;
            }
        }
        if (!s.delays.empty())
        {
            mean /= s.delays.size();
        }
        if (s.delays.size() > 1)
        {
            jitter /= (s.delays.size() - 1);
        }
        // reliability: packets delivered within the deadline / packets sent
        double reliability = s.txPackets ? 100.0 * inDeadline / s.txPackets : 0.0;
        double maxD = s.delays.empty() ? 0 : *std::max_element(s.delays.begin(), s.delays.end());

        csv << tag << "," << schedLabel << "," << ofdma << "," << embbRateMbps << ","
            << urllcIntervalMs << "," << nEmbb << "," << nUrllc << "," << seed << "," << s.ueId
            << "," << s.type << "," << s.distance << "," << s.txPackets << "," << s.rxPackets
            << "," << loss << "," << thr << "," << mean << "," << Percentile(s.delays, 95) << ","
            << Percentile(s.delays, 99) << "," << maxD << "," << jitter << "," << reliability
            << "\n";

        std::cout << "  UE " << s.ueId << " " << s.type << " d=" << (int)s.distance
                  << "m thr=" << thr << " Mbps meanDelay=" << mean
                  << " ms p99=" << Percentile(s.delays, 99) << " ms loss=" << loss << "%\n";
    }

    if (scheduler == "Adaptive")
    {
        // How often did the adaptive rule actually fire? (measurement window only)
        auto& st = NrMacSchedulerOfdmaAdaptive::GetStats();
        std::vector<double> q(st.queueBytes.begin(), st.queueBytes.end());
        double urgentShare = st.dgbrSamples ? 100.0 * st.urgentSamples / st.dgbrSamples : 0.0;
        double slotShare = st.slots ? 100.0 * st.slotsWithUrgent / st.slots : 0.0;
        std::cout << "  Adaptive high=" << adaptHighBytes << " B low=" << adaptLow
                  << " B wait=" << adaptWaitSlots << " slots | URLLC queue (B) p50=" << Percentile(q, 50)
                  << " p90=" << Percentile(q, 90) << " p99=" << Percentile(q, 99)
                  << " | urgent in " << urgentShare << "% of URLLC samples, "
                  << slotShare << "% of slots\n";
        if (!adaptStatsFile.empty())
        {
            bool hdr = !std::ifstream(adaptStatsFile).good();
            std::ofstream af(adaptStatsFile, std::ios::app);
            if (hdr)
            {
                af << "tag,scheduler,embbRateMbps,urllcIntervalMs,seed,adaptHigh,adaptLow,"
                      "queueP50,queueP90,queueP99,urgentSamplePct,urgentSlotPct,adaptWait\n";
            }
            af << tag << "," << schedLabel << "," << embbRateMbps << "," << urllcIntervalMs << ","
               << seed << "," << adaptHighBytes << "," << adaptLow << "," << Percentile(q, 50)
               << "," << Percentile(q, 90) << "," << Percentile(q, 99) << "," << urgentShare
               << "," << slotShare << "," << adaptWaitSlots << "\n";
        }
    }

    Simulator::Destroy();
    return 0;
}
