# Automated validation

Python 3.14.4 | Windows-11-10.0.26300-SP0

Tests: 60 | Duration: 10.147 seconds | Success: True

Localhost socket, protocol, decoder and Tk tests. No physical camera/mic or three-device validation.

| Test | Result | Seconds |
|---|---|---:|
| `tests.test_device_errors.DeviceErrorTests.test_F33_camera_denied_keeps_app_alive_and_releases` | PASS | 0.0357 |
| `tests.test_device_errors.DeviceErrorTests.test_F33_microphone_denied_is_reported` | PASS | 0.0006 |
| `tests.test_device_errors.DeviceErrorTests.test_F71_microphone_stream_is_closed_on_exit` | PASS | 0.0001 |
| `tests.test_end_to_end.EndToEndTests.test_F31_F32_F61_four_python_sessions` | PASS | 0.635 |
| `tests.test_media.MediaTests.test_F23_remove_media_resources` | PASS | 0.0024 |
| `tests.test_media.MediaTests.test_F31_decode_real_jpeg` | PASS | 0.0019 |
| `tests.test_media.MediaTests.test_F37_active_speaker` | PASS | 0.0002 |
| `tests.test_media.MediaTests.test_F61_screen_jpeg` | PASS | 0.0041 |
| `tests.test_media.MediaTests.test_audio_jitter_queue_is_bounded` | PASS | 0.0009 |
| `tests.test_media.MediaTests.test_reject_corrupt_jpeg` | PASS | 0.0357 |
| `tests.test_media.MediaTests.test_reject_oversized_resolution` | PASS | 0.0039 |
| `tests.test_media.MediaTests.test_reject_unknown_participant` | PASS | 0.0012 |
| `tests.test_protocol.ProtocolTests.test_F11_persian_name` | PASS | 0.0001 |
| `tests.test_protocol.ProtocolTests.test_F13_normalize` | PASS | 0.0001 |
| `tests.test_protocol.ProtocolTests.test_F14_bad_codes` | PASS | 0.0002 |
| `tests.test_protocol.ProtocolTests.test_F14_bad_names` | PASS | 0.0001 |
| `tests.test_protocol.ProtocolTests.test_bad_control` | PASS | 0.0001 |
| `tests.test_protocol.ProtocolTests.test_bounded_fragment_cache` | PASS | 0.0043 |
| `tests.test_protocol.ProtocolTests.test_control_round_trip` | PASS | 0.0001 |
| `tests.test_protocol.ProtocolTests.test_control_size_limit` | PASS | 0.0002 |
| `tests.test_protocol.ProtocolTests.test_duplicate_audio_and_sequence_wrap` | PASS | 0.0 |
| `tests.test_protocol.ProtocolTests.test_fragment_loss_and_late_frame` | PASS | 0.0 |
| `tests.test_protocol.ProtocolTests.test_fragment_reorder` | PASS | 0.0 |
| `tests.test_protocol.ProtocolTests.test_invalid_audio_length` | PASS | 0.0 |
| `tests.test_protocol.ProtocolTests.test_rate_limit` | PASS | 0.0 |
| `tests.test_protocol.ProtocolTests.test_registration` | PASS | 0.0 |
| `tests.test_protocol.ProtocolTests.test_udp_bad_header` | PASS | 0.0001 |
| `tests.test_reconnect.ReconnectTests.test_F73_client_recovers_without_duplicate` | PASS | 0.8556 |
| `tests.test_reconnect.ReconnectTests.test_F73_server_restart_recovers` | PASS | 0.834 |
| `tests.test_server.ServerTests.test_F11_F21_join_snapshot` | PASS | 0.0701 |
| `tests.test_server.ServerTests.test_F14_F32_capacity_four` | PASS | 0.1082 |
| `tests.test_server.ServerTests.test_F14_duplicate_name_case_insensitive` | PASS | 0.0412 |
| `tests.test_server.ServerTests.test_F14_invalid_join` | PASS | 0.0248 |
| `tests.test_server.ServerTests.test_F15_F71_room_cleanup` | PASS | 0.0315 |
| `tests.test_server.ServerTests.test_F22_F23_presence_join_leave` | PASS | 0.0571 |
| `tests.test_server.ServerTests.test_F24_invalid_resume_cannot_hijack` | PASS | 0.066 |
| `tests.test_server.ServerTests.test_F24_resume_replaces_connection` | PASS | 0.0505 |
| `tests.test_server.ServerTests.test_F31_four_way_udp_relay` | PASS | 0.2373 |
| `tests.test_server.ServerTests.test_F42_state_visibility` | PASS | 0.059 |
| `tests.test_server.ServerTests.test_F51_F53_chat_literal_and_timestamp` | PASS | 0.0624 |
| `tests.test_server.ServerTests.test_F52_chat_limit` | PASS | 0.042 |
| `tests.test_server.ServerTests.test_F54_large_history_uses_bounded_messages` | PASS | 0.0988 |
| `tests.test_server.ServerTests.test_F62_screen_stop` | PASS | 0.0448 |
| `tests.test_server.ServerTests.test_F63_screen_lock_and_release_on_exit` | PASS | 0.0692 |
| `tests.test_server.ServerTests.test_F72_heartbeat_removes_silent_peer` | PASS | 2.0695 |
| `tests.test_server.ServerTests.test_F72_ping_keeps_peer_alive` | PASS | 2.5143 |
| `tests.test_server.ServerTests.test_bandwidth_and_pending_queue_bounded` | PASS | 0.0961 |
| `tests.test_server.ServerTests.test_degraded_network_delay` | PASS | 0.233 |
| `tests.test_server.ServerTests.test_degraded_network_total_loss` | PASS | 0.2836 |
| `tests.test_server.ServerTests.test_invalid_state` | PASS | 0.0456 |
| `tests.test_server.ServerTests.test_oversized_control_and_rate_limits` | PASS | 0.0749 |
| `tests.test_server.ServerTests.test_room_isolation` | PASS | 0.0697 |
| `tests.test_server.ServerTests.test_udp_cross_room_isolation` | PASS | 0.2709 |
| `tests.test_server.ServerTests.test_udp_forged_token_and_mute_rejected` | PASS | 0.2438 |
| `tests.test_ui.UITests.test_F12_invite_copy` | PASS | 0.1002 |
| `tests.test_ui.UITests.test_F14_bad_input_stays_in_lobby` | PASS | 0.0731 |
| `tests.test_ui.UITests.test_F23_removes_tile` | PASS | 0.0984 |
| `tests.test_ui.UITests.test_F34_grid_does_not_reserve_inactive_rows` | PASS | 0.0942 |
| `tests.test_ui.UITests.test_F53_chat_is_literal` | PASS | 0.0861 |
| `tests.test_ui.UITests.test_F71_leave_resets_members` | PASS | 0.1013 |
