# Tên nhóm: NPH

## Thành viên

- 2A202604077 | Dương Thị Huyền | 26ai.huyendt4@vinuni.edu.vn
- 2A202604079 | Hoàng Thị Thanh Nga | 26ai.ngahtt@vinuni.edu.vn
- <Mã học viên> | <Họ và tên đầy đủ của Phương> | <email VinUni hoặc Gmail>

## Phân công công việc

Mỗi thành viên chịu trách nhiệm một luồng chức năng, kiểm thử luồng đó và viết phần giải thích tương ứng. Đây là phân công công việc để rà soát và trình bày bài chung, không phải nhật ký xác nhận đóng góp đã thực hiện.

| Thành viên      | File sở hữu chính                                                                                         | Nhiệm vụ và sản phẩm bàn giao                                                                                                                                                              | Tiêu chí nghiệm thu                                                                                                                      |
| --------------- | --------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ | ---------------------------------------------------------------------------------------------------------------------------------------- |
| Dương Thị Huyền | harness/pipelines/script_pipeline.py; harness/agent/perception.py; harness/agent/memory.py                | Hoàn thiện script Tiền Sảnh và fallback; chờ DOM, lọc phần tử ẩn; quản lý bộ nhớ ba ngăn, nâng mã tem có bằng chứng và hạ trạng thái form; bàn giao dữ kiện có nguồn cho hai luồng còn lại | Pipeline, Perception, Memory; cặp A và D: không nâng mã tem sớm, không mất dữ kiện bền khi form dựng lại                                 |
| Nga             | harness/agent/router.py; harness/agent/compress_context.py; harness/agent/agent_loop.py; harness/SKILL.md | Chọn model theo ngữ nghĩa; bật thị giác; chia SOP theo context; nén ngữ cảnh giữ bằng chứng; giới hạn lượt gọi, xử lý JSON lỗi; thu số liệu model/token/chi phí khi có API                 | Router, CompressContext, AgentLoop, three-layer instructions; không dựa thứ tự phòng, không mất ref hay delegation, không vượt ngân sách |
| Phương          | harness/agent/security_gate.py; harness/agent/browser_tools.py; harness/agent/evidence.py                 | Cổng an ninh; origin/OTP/nguồn dữ kiện/chống gửi trùng; thực thi có kiểm ref và region; đối soát Sổ năm cột; thu bằng chứng an toàn và lỗi hộp đen                                         | SecurityGate, BrowserTools; cặp B và C: khớp chính xác mã phiếu, chặn PAID gửi lại, cho retry hợp lệ và bàn giao OTP                     |

## Ranh giới phối hợp

- **Huyền → Nga/Phương:** bàn giao Snapshot và bộ nhớ có bằng chứng theo schema runtime. Phương đọc dữ kiện để kiểm tra, không viết lại logic nâng cấp của memory.py.
- **Nga → Phương:** bàn giao Action đúng định dạng, ref và region hiện tại. Nga không thực thi trình duyệt hay tự bỏ qua security_gate.
- **Phương → Nga/Huyền:** bàn giao kết quả ALLOW/BLOCK/REQUIRE_HANDOFF và kết luận đối soát; Nga dùng kết quả để chọn bước sau, Huyền giữ dữ kiện bền khi form mất hiệu lực.
- Mỗi file có một người sở hữu chính. Nếu cần sửa file của người khác, gửi yêu cầu và thống nhất trước; thay đổi schema phải được cả bên cung cấp lẫn bên sử dụng kiểm thử.
- harness/adapters.py chỉ dùng để nối chín hàm; Huyền quản lý thay đổi tích hợp khi cần. Không sửa vùng bị khóa, không sửa tests để làm xanh kết quả.

## Báo cáo và kiểm thử chung

| Thành viên | Phần báo cáo và bằng chứng phụ trách                                                                                                      |
| ---------- | ----------------------------------------------------------------------------------------------------------------------------------------- |
| Huyền      | Mục 1: pipeline, quan sát, bộ nhớ; ghi môi trường và kết quả kiểm thử; tổng hợp bản cuối từ nội dung hai bạn bàn giao                     |
| Nga        | Mục 1: routing, prompt, vòng suy luận và SOP; Mục 2: bảng số liệu model thật, token, chi phí, điều kiện đo; phân biệt rõ mô phỏng và live |
| Phương     | Mục 1: an ninh và thực thi; Mục 3: phân tích một lỗi từ hộp đen, cách sửa và giới hạn; kết quả cặp an toàn A–D                            |

Mỗi người chạy test phần mình trước khi bàn giao. Sau tích hợp, cả nhóm rà kết quả end-to-end hai đề và preflight; Huyền tổng hợp báo cáo, Nga đối chiếu số liệu, Phương kiểm tra an toàn và phạm vi file. Không ghi số liệu chưa đo hoặc nhận là điểm chính thức từ test offline. Cả ba xác nhận bản cuối trước khi nộp cổng.
