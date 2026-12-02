"""Use the reviewed hand's measured time for a configured event."""


def adopt_measured_time(row, hand):
    other_hand = {'left': 'right', 'right': 'left'}[hand]
    measured_time = row[hand + '_time_corrected_ms']
    if measured_time == '':
        raise ValueError(f"No measured {hand} time for {row['trial_id']} {row['sensor']} #{row['clap_no']}")
    shift = row['right_clock_shift_ms'] if hand == 'right' else 0
    assert measured_time == row[hand + '_time_original_ms'] + shift - row['trial_origin_left_ms']
    decision = dict(trial_id=row['trial_id'], sensor=row['sensor'], clap_no=row['clap_no'],
                    adopted_hand=hand, previous_final_time_ms=row['mean_time_ms'], adopted_time_ms=measured_time)
    row['mean_time_ms'] = measured_time
    row['record_status'] = 'single_hand_observed_' + hand
    row[other_hand + '_method'] = 'not_used_for_final_time_user_review'
    label = {'left': '左', 'right': '右'}[hand]
    row['review_note'] = ('2026-11-06ユーザー指定：' + label + 'の補正後実測ピーク時刻を採用。'
                          '左右平均ではない。反対側の候補は履歴として保持。')
    row['imputed'] = False
    return decision
