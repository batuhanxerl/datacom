#include "nr-mac-scheduler-ofdma-adaptive.h"

#include "ns3/log.h"
#include "ns3/nr-mac-scheduler-lcg.h"
#include "ns3/simulator.h"
#include "ns3/uinteger.h"

namespace ns3
{

NS_LOG_COMPONENT_DEFINE("NrMacSchedulerOfdmaAdaptive");
NS_OBJECT_ENSURE_REGISTERED(NrMacSchedulerOfdmaAdaptive);

static Time g_statsStart = Seconds(0);

// ---------------------------------------------------------------- UE info

uint32_t
NrMacSchedulerUeInfoAdaptive::GetDgbrQueueBytes() const
{
    uint32_t bytes = 0;
    for (const auto& ueLcg : m_dlLCG)
    {
        for (const auto lcId : ueLcg.second->GetActiveLCIds())
        {
            const auto& lc = ueLcg.second->GetLC(lcId);
            if (lc->m_resourceType == nr::LogicalChannelConfigListElement_s::QBT_DGBR)
            {
                bytes += lc->m_rlcTransmissionQueueSize + lc->m_rlcRetransmissionQueueSize;
            }
        }
    }
    return bytes;
}

bool
NrMacSchedulerUeInfoAdaptive::CompareUeWeightsDl(const NrMacSchedulerNs3::UePtrAndBufferReq& lue,
                                                 const NrMacSchedulerNs3::UePtrAndBufferReq& rue)
{
    auto l = dynamic_cast<NrMacSchedulerUeInfoAdaptive*>(lue.first.get());
    auto r = dynamic_cast<NrMacSchedulerUeInfoAdaptive*>(rue.first.get());
    if (l->m_urgent != r->m_urgent)
    {
        return l->m_urgent; // urgent UE goes first
    }
    return NrMacSchedulerUeInfoPF::CompareUeWeightsDl(lue, rue); // otherwise plain PF
}

// ---------------------------------------------------------------- scheduler

TypeId
NrMacSchedulerOfdmaAdaptive::GetTypeId()
{
    static TypeId tid =
        TypeId("ns3::NrMacSchedulerOfdmaAdaptive")
            .SetParent<NrMacSchedulerOfdmaPF>()
            .AddConstructor<NrMacSchedulerOfdmaAdaptive>()
            .AddAttribute("HighThresholdBytes",
                          "DGBR (URLLC) queue size at which a UE becomes urgent [bytes]",
                          UintegerValue(1000),
                          MakeUintegerAccessor(&NrMacSchedulerOfdmaAdaptive::m_highThreshold),
                          MakeUintegerChecker<uint32_t>())
            .AddAttribute("LowThresholdBytes",
                          "DGBR (URLLC) queue size below which a UE stops being urgent [bytes]",
                          UintegerValue(500),
                          MakeUintegerAccessor(&NrMacSchedulerOfdmaAdaptive::m_lowThreshold),
                          MakeUintegerChecker<uint32_t>())
            .AddAttribute("MaxWaitSlots",
                          "A UE whose DGBR queue has not drained for this many consecutive "
                          "slots becomes urgent (0 disables the waiting trigger)",
                          UintegerValue(4),
                          MakeUintegerAccessor(&NrMacSchedulerOfdmaAdaptive::m_maxWaitSlots),
                          MakeUintegerChecker<uint32_t>());
    return tid;
}

NrMacSchedulerOfdmaAdaptive::NrMacSchedulerOfdmaAdaptive()
    : NrMacSchedulerOfdmaPF()
{
}

NrMacSchedulerOfdmaAdaptive::Stats&
NrMacSchedulerOfdmaAdaptive::GetStats()
{
    static Stats stats;
    return stats;
}

void
NrMacSchedulerOfdmaAdaptive::SetStatsStart(Time t)
{
    g_statsStart = t;
}

std::shared_ptr<NrMacSchedulerUeInfo>
NrMacSchedulerOfdmaAdaptive::CreateUeRepresentation(
    const NrMacCschedSapProvider::CschedUeConfigReqParameters& params) const
{
    return std::make_shared<NrMacSchedulerUeInfoAdaptive>(
        GetFairnessIndex(),
        params.m_rnti,
        params.m_beamId,
        std::bind(&NrMacSchedulerOfdmaAdaptive::GetNumRbPerRbg, this));
}

std::function<bool(const NrMacSchedulerNs3::UePtrAndBufferReq& lhs,
                   const NrMacSchedulerNs3::UePtrAndBufferReq& rhs)>
NrMacSchedulerOfdmaAdaptive::GetUeCompareDlFn() const
{
    return NrMacSchedulerUeInfoAdaptive::CompareUeWeightsDl;
}

void
NrMacSchedulerOfdmaAdaptive::BeforeDlSched(const UePtrAndBufferReq& ue,
                                           const FTResources& assignableInIteration) const
{
    // PF part: potential throughput of this UE in this slot
    NrMacSchedulerOfdmaPF::BeforeDlSched(ue, assignableInIteration);

    // Adaptive part: update the urgent flag once per slot (hysteresis)
    auto uePtr = std::dynamic_pointer_cast<NrMacSchedulerUeInfoAdaptive>(ue.first);
    uint32_t q = uePtr->GetDgbrQueueBytes();
    if (q == 0)
    {
        uePtr->m_urgent = false;
        uePtr->m_waitSlots = 0;
        uePtr->m_prevQueue = 0;
        uePtr->m_lastSeen = Simulator::Now();
        return; // no URLLC data waiting (eMBB UE, or empty URLLC queue)
    }
    // Waiting counter. Start again from zero if the UE was not active in the previous slot
    // (its queue was empty there), or if the queue shrank since the last round (it was served);
    // otherwise one more slot of waiting. Count at most once per scheduling round.
    const Time now = Simulator::Now();
    if (uePtr->m_lastSeen != now)
    {
        bool consecutive = uePtr->m_lastSeen == m_prevRound && m_prevRound >= Time(0) &&
                           now - m_prevRound <= m_minGap + m_minGap / 2;
        if (!consecutive)
        {
            uePtr->m_waitSlots = 0;
            uePtr->m_prevQueue = 0;
        }
        uePtr->m_waitSlots = (q < uePtr->m_prevQueue) ? 0 : uePtr->m_waitSlots + 1;
        uePtr->m_prevQueue = q;
        uePtr->m_lastSeen = now;
    }
    bool waitedTooLong = m_maxWaitSlots > 0 && uePtr->m_waitSlots >= m_maxWaitSlots;

    if (q >= m_highThreshold || waitedTooLong)
    {
        uePtr->m_urgent = true;
    }
    else if (q < m_lowThreshold)
    {
        uePtr->m_urgent = false;
    }
    m_anyUrgentThisSlot |= uePtr->m_urgent;

    if (Simulator::Now() >= g_statsStart)
    {
        auto& s = GetStats();
        s.dgbrSamples++;
        s.urgentSamples += uePtr->m_urgent ? 1 : 0;
        s.queueBytes.push_back(q);
    }
    NS_LOG_DEBUG("UE " << uePtr->m_rnti << " DGBR queue " << q << " B urgent "
                       << uePtr->m_urgent);
}

NrMacSchedulerNs3::BeamSymbolMap
NrMacSchedulerOfdmaAdaptive::AssignDLRBG(uint32_t symAvail, const ActiveUeMap& activeDl) const
{
    m_anyUrgentThisSlot = false;
    const Time now = Simulator::Now();
    if (now != m_curRound)
    {
        if (m_curRound >= Time(0))
        {
            m_minGap = std::min(m_minGap, now - m_curRound);
        }
        m_prevRound = m_curRound;
        m_curRound = now;
    }
    auto ret = NrMacSchedulerOfdmaPF::AssignDLRBG(symAvail, activeDl);
    if (Simulator::Now() >= g_statsStart)
    {
        auto& s = GetStats();
        s.slots++;
        s.slotsWithUrgent += m_anyUrgentThisSlot ? 1 : 0;
    }
    return ret;
}

} // namespace ns3
