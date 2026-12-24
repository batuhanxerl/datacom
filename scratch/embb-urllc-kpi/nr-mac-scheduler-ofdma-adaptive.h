// Traffic-adaptive OFDMA scheduler for mixed eMBB / URLLC downlink traffic.
//
// Behaves exactly like the 5G-LENA Proportional Fair (PF) scheduler, except that a
// UE whose delay-critical (DGBR, e.g. 5QI 82) queue has grown past a threshold is
// marked "urgent" and served before every non-urgent UE. Two triggers:
//   (1) size:    DGBR queue >= HighThresholdBytes
//   (2) waiting: the DGBR queue has been non-empty and has not drained for
//                MaxWaitSlots consecutive scheduling slots (0 = trigger disabled)
// urgent := (1) or (2) or (urgent before and queue >= LowThresholdBytes)
// The size trigger reacts to heavy URLLC bursts; the waiting trigger catches a
// low-rate URLLC user (e.g. at the cell edge) whose few packets PF keeps postponing.
// The flag is updated once per slot (in BeforeDlSched), so the sort comparator
// stays a pure function.
//
// HighThresholdBytes very large and MaxWaitSlots = 0 -> identical to PF.

#pragma once

#include "ns3/nr-mac-scheduler-ofdma-pf.h"
#include "ns3/nr-mac-scheduler-ue-info-pf.h"

#include <algorithm>
#include <cstdint>
#include <vector>

namespace ns3
{

/// PF UE representation plus the per-UE "urgent" flag of the adaptive scheduler.
class NrMacSchedulerUeInfoAdaptive : public NrMacSchedulerUeInfoPF
{
  public:
    NrMacSchedulerUeInfoAdaptive(float alpha, uint16_t rnti, BeamId beamId, const GetRbPerRbgFn& fn)
        : NrMacSchedulerUeInfoPF(alpha, rnti, beamId, fn)
    {
    }

    /// Bytes waiting in the delay-critical (DGBR) DL logical channels of this UE
    uint32_t GetDgbrQueueBytes() const;

    /// Urgent UEs first; inside each group, the normal PF metric decides.
    static bool CompareUeWeightsDl(const NrMacSchedulerNs3::UePtrAndBufferReq& lue,
                                   const NrMacSchedulerNs3::UePtrAndBufferReq& rue);

    bool m_urgent{false};    //!< current priority state (with hysteresis)
    uint32_t m_prevQueue{0};  //!< DGBR queue seen in the previous scheduling round
    uint32_t m_waitSlots{0};  //!< consecutive rounds with DGBR data that did not drain
    Time m_lastSeen{Time(-1)}; //!< scheduling round in which this UE was last in the active list
};

class NrMacSchedulerOfdmaAdaptive : public NrMacSchedulerOfdmaPF
{
  public:
    static TypeId GetTypeId();
    NrMacSchedulerOfdmaAdaptive();

    /// Counters shared by all instances (one gNB per process in our scenario).
    struct Stats
    {
        uint64_t dgbrSamples{0};  //!< (slot, URLLC UE) pairs seen with data
        uint64_t urgentSamples{0}; //!< ... of which marked urgent
        uint64_t slotsWithUrgent{0}; //!< scheduling rounds with at least one urgent UE
        uint64_t slots{0};           //!< scheduling rounds with any DL data
        std::vector<uint32_t> queueBytes; //!< DGBR queue size per sample (measurement window)
    };

    static Stats& GetStats();
    /// Only samples taken after this time are stored in Stats (skip warm-up)
    static void SetStatsStart(Time t);

  protected:
    std::shared_ptr<NrMacSchedulerUeInfo> CreateUeRepresentation(
        const NrMacCschedSapProvider::CschedUeConfigReqParameters& params) const override;

    std::function<bool(const NrMacSchedulerNs3::UePtrAndBufferReq& lhs,
                       const NrMacSchedulerNs3::UePtrAndBufferReq& rhs)>
    GetUeCompareDlFn() const override;

    void BeforeDlSched(const UePtrAndBufferReq& ue,
                       const FTResources& assignableInIteration) const override;

    BeamSymbolMap AssignDLRBG(uint32_t symAvail, const ActiveUeMap& activeDl) const override;

  private:
    uint32_t m_highThreshold{1000}; //!< bytes: enter urgent state
    uint32_t m_lowThreshold{500};   //!< bytes: leave urgent state
    uint32_t m_maxWaitSlots{4};     //!< slots: waiting trigger (0 = off)
    mutable bool m_anyUrgentThisSlot{false};
    // A UE with an empty queue is not in the active list, so BeforeDlSched is not called for it.
    // To know whether a UE waited in *consecutive* slots we remember the scheduling rounds.
    mutable Time m_curRound{Time(-1)};  //!< time of the current scheduling round
    mutable Time m_prevRound{Time(-1)}; //!< time of the previous scheduling round
    mutable Time m_minGap{Time::Max()}; //!< shortest gap between rounds seen (= slot length)
};

} // namespace ns3
