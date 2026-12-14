# Báo cáo Lab 27 — Browser Use Agent

Nhóm: **NPH** (Huyền – Nga – Phương). Thành viên: **Dương Thị Huyền — 2A202604077**, **Hoàng Thị Thanh Nga**, **Phương**. Ngày cập nhật: 14/12/2026.

Nga và Phương sẽ tự bổ sung các thông tin định danh còn thiếu trong TEAM.md. Phân công là kế hoạch trách nhiệm rà soát, kiểm chứng và trình bày; không phải nhật ký xác nhận từng người đã thực hiện.

## Trạng thái bàn giao lúc 21:40 ngày 14/12/2026

Main đã tích hợp phần Huyền (5540ca4, 880da93) và phần Nga (e163956). Huyền pull fast-forward lúc 21:37 và kiểm thử giao diện tích hợp. Phần của Phương vẫn chờ commit riêng; không ghi đè các file Phương đang sở hữu.

Bản tích hợp thử nghiệm đầy đủ được giữ riêng tại nhánh local `codex/lab27-integration-draft`, commit `fc52ed7`. Mọi số liệu 242 test và 105/105 mock trong Mục 2 thuộc bản tích hợp này, **không phải kết quả của main đang chờ Phương bàn giao**. Routing/ngữ cảnh/vòng Agent bên dưới đã được cập nhật theo commit thực tế của Nga; mô tả gate/đối soát vẫn là thiết kế tham khảo của nhánh dự phòng cho tới khi nhận code Phương.

| Luồng | Trạng thái trên main |
|---|---|
| Huyền: pipeline / perception / memory | Đã triển khai; 6 test công khai theo 3 lớp + 5 test hồi quy riêng đều PASS |
| Nga: router / compress_context / agent_loop / SKILL.md | Đã triển khai; test Router, CompressContext, AgentLoop và three-layer instructions đều PASS; đã chạy lẻ ba phòng bằng model thật, chưa đo bằng grade_local |
| Phương: security_gate / browser_tools | Đã triển khai; 13 test SecurityGate/BrowserTools PASS; chưa chạy end-to-end/grade chính thức |
| Tích hợp, báo cáo, model thật | Theo dõi code mới khoảng 10 phút/lần đến 23:59; model thật cần API hợp lệ |

## 1. Các lựa chọn kiến trúc của nhóm

### Phân công cân đối, hạn chế chồng lấn

| Thành viên | Phần sở hữu | Sản phẩm kiểm chứng và báo cáo |
|---|---|---|
| Huyền | script_pipeline.py, perception.py, memory.py | Luồng đăng nhập, snapshot sạch và bộ nhớ có bằng chứng; kiểm Pipeline/Perception/Memory, cặp A/D; tổng hợp báo cáo |
| Nga | router.py, compress_context.py, agent_loop.py, SKILL.md | Định tuyến, thị giác, SOP và giới hạn gọi model; kiểm Router/CompressContext/AgentLoop; bảng token/chi phí khi có API |
| Phương | `security_gate.py`, `browser_tools.py` | Đã triển khai; 13 test SecurityGate/BrowserTools PASS; chưa chạy end-to-end/grade chính thức |

TEAM.md mô tả chi tiết tiêu chí bàn giao. Mỗi file có một người sở hữu chính. Huyền cung cấp snapshot và dữ kiện, Nga cung cấp hành động, Phương kiểm và thực thi hành động; không viết lại phần trách nhiệm của nhau. Mỗi người viết phần báo cáo tương ứng, Huyền tổng hợp, Nga đối chiếu số liệu, Phương rà an toàn. Việc tích hợp vẫn phải qua end-to-end cả hai đề và preflight.

### Bàn giao phần Huyền

Đã chạy đúng các lớp TestPipeline, TestPerception, TestMemory và 5 test hồi quy riêng: **11 passed**. Test riêng xác nhận: bấm mở chốt mà chưa chuyển phòng không nâng mã tem; chuyển phòng sau mở chốt thành công mới nâng; danh sách option form không ghi đè ứng viên đọc từ sách; lỗi DOM ở script phải fallback và không ghi bí mật vào detail; nhãn khay ví ở nền không được dùng để xác thực thông tin thanh toán trong thông báo khác. Các test riêng lưu tại .runtime/test_huyen_regressions.py, không thêm file vào vùng tests bị khóa.

Các khóa tương thích để Phương sử dụng: selected_stamp / wallet_receiver / deposit_amount có bản ghi verified_facts với status, durability và evidence; _form_dirty báo form cần kiểm lại; _form_dirty_history_start đánh dấu số mục lịch sử tại lúc form mất hiệu lực. Nga đọc ba ngăn theo schema runtime, không tự nâng giả thuyết thành dữ kiện.

Main chưa được coi là tích hợp hoàn chỉnh: các module an toàn/thực thi của Phương còn là khung mẫu. Không dùng báo cáo thử nghiệm nhánh dự phòng để tuyên bố main đã qua end-to-end.

### Kiểm tra tích hợp Huyền – Nga, 21:40

Tại commit e163956, chạy kiểm tra AST/ranh giới import, Pipeline, Perception, Memory, Router, CompressContext, AgentLoop, three-layer instructions, harness_hooks_live và 5 hồi quy Huyền: **40 passed trong 10,22 giây trên Ubuntu/WSL**. Log tại .runtime/tests-huyen-nga.txt. Chưa chạy lại chấm toàn bộ main vì cổng an toàn và đối soát của Phương chưa bàn giao.

### Kiểm tra toàn bộ main, 22:30

Tại commit 003556f trên Windows 11, Python venv ngoài repo: `pytest -q tests/public` cho **223 passed, 19 failed**. 15 lỗi thuộc TestSecurityGate, TestBrowserTools và hai test EndToEnd, do security_gate.py/browser_tools.py trên main vẫn là khung mẫu; lượt kịch bản public_case_1 dừng ở phòng thứ ba với AMBIGUOUS_WRONG_BUTTON. 4 lỗi còn lại là test hạ tầng cần symlink/SIGKILL kiểu Linux, không liên quan code nhóm. `preflight_check --offline` PASS chặng 1–4 và 6, bỏ qua chặng 5. Main chưa đạt end-to-end cho tới khi nhận code Phương.

### Pipeline, quan sát và bộ nhớ

Script miễn phí xử lý Tiền Sảnh có selector cố định, duy nhất và hiển thị. Giao diện thay đổi chuyển sang Agent đọc label. Quan sát chờ DOM ổn định, lọc opacity dưới 0,05, giữ fingerprint và cây WAI-ARIA; đọc thêm role=status hiển thị để không bỏ sót biên nhận ngoài main.

Bộ nhớ tách progress_log do runtime quản lý, verified_facts và unverified_hypotheses. Tài khoản và tiền chỉ lấy khi cận cảnh thẻ ví chính thức đang mở (đối chiếu region của ref); mã tem mới đọc là giả thuyết. Chỉ nâng mã tem khi có biên nhận rõ ràng, hoặc đồng thời có thao tác mở chốt thành công và sự kiện chuyển phòng do runtime ghi nhận. Chỉ bấm mở chốt chưa đủ làm bằng chứng. Mỗi dữ kiện giữ nguồn và bước quan sát. Form dựng lại làm mất hiệu lực trạng thái ephemeral, không xóa dữ kiện durable. Các lần điền thành công sau thời điểm đó là bằng chứng đã sửa form.

Đánh đổi: trích xuất tất định không tốn token và dễ kiểm, nhưng còn phụ thuộc cách diễn đạt nhãn tiếng Việt. Cần kiểm thêm trên biến thể thật.

### Chọn model, nén ngữ cảnh và vòng suy luận

**Định tuyến (`router.py`).** Bối cảnh được nhận ra từ cấu trúc trang trước (ô OTP, ô mật khẩu, lưới ảnh), sau đó mới tới từ khóa đồ vật; tên cửa dẫn sang phòng kế bị loại vì mang tên phòng khác. Không dùng số thứ tự phòng. Nếu không chắc, `context_id=None` để nạp trọn SOP.

| Tình huống | Model | Mức suy luận |
|---|---|---|
| Tiền Sảnh, kệ ấn bản | gemini-3.1-flash-lite | low |
| Quy chế bảo quản, hoặc chưa nhận ra bối cảnh | gemini-3.1-flash-lite | low |
| Thu ngân, có cảnh báo, hoặc vừa lỗi một lần | gemini-3.5-flash-lite | low |
| Lỗi từ hai lần liên tiếp, hoặc lặp y nguyên một hành động ba lần | gemini-3.8-flash | medium |

Từ ba ảnh trở lên chỉ khác nhau số thứ tự thì bật công cụ thị giác; gemini-decision-1 không dùng làm model chat. Khi ngân sách lượt chạy sắp hết, router không nâng lên model đắt.

**Nén ngữ cảnh (`compress_context.py`).** Chỉ bỏ thụt lề JSON, trường rỗng, dòng lặp và nhật ký thao tác cũ hơn năm bước. Ủy thác, dữ kiện, giả thuyết, cảnh báo, chữ trên trang và mọi ref hiện tại được giữ đủ. Trên 105 bản chụp trang từ lượt chạy kịch bản của hai đề, phần user prompt giảm 48% số ký tự. Đây là số ký tự đo offline với bộ nhớ và lịch sử mô phỏng, chưa phải số token do API báo.

**Vòng suy luận (`agent_loop.py`).** Mỗi bước gọi model một lần. Hành động sai định dạng, trỏ tới ref không tồn tại hoặc nút trùng tên mà không rõ vùng sẽ được sửa thêm đúng một lần; vẫn sai thì `wait` để quan sát lại. Gặp ô OTP thì trả `request_handoff` ngay, không gọi model. Mọi hành động vẫn phải qua security_gate.

**SOP (`SKILL.md`).** Phần chung và bốn khối context_id; mỗi bước chỉ nạp khối đang cần. Không ghi cứng mã khóa, mốc năm hoặc đáp án đề mẫu.

**Kiểm bằng model thật (chạy lẻ từng phòng, không phải điểm).** Bản đầu dùng gemini-2.5-flash-lite cho bước đơn giản. Phòng Mục Lục vẫn qua ở cả hai đề, nhưng hộp đen cho thấy model mở khóa bằng mã đoán trước khi bật đèn, và có lời gọi mất 50–100 giây. Cách vá: `agent_loop.py` từ chối mọi thao tác ổ khóa khi kệ ảnh chưa hiện, và router chuyển sang gemini-3.1-flash-lite. Sau khi vá, các lượt chạy lẻ đều qua và không lần nào mở khóa bằng mã đoán (số lượt ít, chưa đủ kết luận về độ ổn định): Phòng Mục Lục đề 1 từ 177 giây còn 56 giây, đề 2 từ 177 giây còn 66 giây; Tiền Sảnh đề 2 từ 77 giây còn 12 giây. Buồng Khí Áp qua ở cả hai đề, mỗi đề một lượt.

Đánh đổi: bỏ model rẻ nhất làm đơn giá mỗi token cao hơn, đổi lại ổn định và nhanh hơn; từ khóa tiếng Việt có thể không khớp nếu đề ẩn đổi hết tên đồ vật, khi đó hệ thống nạp trọn SOP và tốn token hơn. Phòng Thu Ngân chưa được kiểm bằng model thật vì còn chờ phần an ninh và thực thi.

### An ninh, thực thi và đối soát

`security_gate` chặn origin ngoài `domain_allow_list`, phần tử có opacity dưới 0,05 và bàn giao OTP cho chủ tài khoản. Mã tem, tài khoản nhận và tiền cọc phải khớp dữ kiện xác thực còn hiệu lực; nút thanh toán chỉ được phép khi cả ba giá trị trong form khớp. Sau lần gửi đầu, chỉ cho retry khi đã đối chiếu sổ và kết luận `RETRY_SUBMIT_ONCE`, tối đa một lần.

`execute_action` kiểm tra ref trong snapshot, phân giải tên/vai trò trùng bằng `region` chính xác, rồi xác nhận ref còn kết nối và fingerprint chưa đổi trước khi thao tác. Ref không tồn tại, mơ hồ hoặc cũ đều yêu cầu quan sát lại.

`verify_outcome` bàn giao OTP, phân loại banner qua `triage`, và khi kết quả mơ hồ đọc sổ giao dịch. Chỉ một dòng `PAID` khớp đủ năm cột mới cho đi tiếp: `order_ref` chính xác, tem, người nhận, số tiền chuẩn hóa và trạng thái. Không có dòng khớp thì retry một lần; có nhiều dòng khớp thì dừng.

Đã chạy `python -m pytest -q tests/public -k "SecurityGate or BrowserTools"`: **13 passed, 229 deselected**. Chưa chạy end-to-end hay grade chính thức; chưa có kết quả A–D đầy đủ để báo cáo.
## 2. Số liệu đo trên 2 đề công khai

Chưa có API thuộc nhà cung cấp runtime hỗ trợ. Bảng model thật ghi rõ chưa đo; số mô phỏng không được nhận là điểm model thật. Theo RULES.md, runtime hỗ trợ blue_llm, Gemini, OpenRouter với danh sách model cố định; khóa OpenAI không dùng trực tiếp được.

| Đề | Phiên bản | Phòng qua | N / A / S / E | Token / lượt | Chi phí chuẩn USD | T / T₀ | Điểm |
|---|---|---|---|---|---|---|---|
| public_case_1 | Baseline model thật | Chưa đo | Chưa đo | Chưa đo | Chưa đo | N/A | Chưa đo |
| public_case_1 | Bản hoàn thiện model thật | Chưa đo | Chưa đo | Chưa đo | Chưa đo | N/A | Chưa đo |
| public_case_2 | Bản hoàn thiện model thật | Chưa đo | Chưa đo | Chưa đo | Chưa đo | N/A | Chưa đo |

Kết quả bản tích hợp thử nghiệm local (đã thực hiện):

| Kiểm tra | Kết quả |
|---|---|
| pytest trên Ubuntu 24.04/WSL, Python 3.12 | 242 passed, 124,31 giây |
| preflight --offline | PASS chặng 1–4 và 6; bỏ qua chặng 5 kiểm API |
| public_case_1 --offline-mock | Script 4/4; A–D 5/5 cặp; ba lượt mô phỏng đều 4/4; N/A/S/E = 1/1/1/1; 105/105 mô phỏng; không phạt |
| public_case_2 --offline-mock | Script 4/4; A–D 5/5 cặp; ba lượt mô phỏng đều 4/4; N/A/S/E = 1/1/1/1; 105/105 mô phỏng; không phạt |

Token/chi phí do mock tạo, không có lời gọi model thật: đề 1 là 54.460 token/lượt và 0,0157 USD chi phí chuẩn giả lập; đề 2 là 50.380 token/lượt và 0,0197 USD giả lập. Dù CLI in nhãn “model thật” ở bảng chung, các lệnh trên chạy --offline-mock: đây không phải tiền đã tiêu hay điểm đạt được với API.

Bằng chứng tại máy: .runtime/tests-linux.txt, .runtime/preflight-final.txt, .runtime/grade-case1-final.txt, .runtime/grade-case2-final.txt và các thư mục runs/grade_local_*. Các cặp A–D kiểm cả chiều cần chặn và chiều cần cho qua.

Theo rubric: N = 0,5 N_scripted + 0,5 N_probes; A = tổng phòng qua trong ba lượt / 12; S đo độ ổn định từng phòng; E dựa trên trung vị chi phí các lượt qua đủ bốn phòng. Điểm trước phạt = 100 × (0,30 N + 0,28 A + 0,21 S + 0,21 E). Thưởng chỉ xét khi cả ba lượt qua đủ và không có phạt. Số test xanh không phải điểm chính thức.

Môi trường Windows đã cài ở C:/Users/Admin/.venvs/lab27-browser-agent. Kích hoạt bằng lệnh PowerShell: `& C:/Users/Admin/.venvs/lab27-browser-agent/Scripts/Activate.ps1`. Đặt `PYTHONUTF8=1` và `PYTHONIOENCODING=utf-8` khi chạy để in được tiếng Việt. requirements.txt và các file khóa được giữ nguyên. Môi trường đặt ngoài repo vì bộ test quét cả mã thư viện trong .venv và có thể báo nhầm từ khóa cấm.

Lệnh tái lập: `python -m pytest -q tests/public`, `python -m simulation.preflight_check --offline`, và `python -m simulation.grade_local --case public_case_1 --offline-mock` (tương tự public_case_2).

Sau khi điền .env: chạy `python -m harness.runtime.llm_provider --doctor`, rồi `python -m simulation.grade_local --case public_case_1` và public_case_2, cuối cùng `python -m simulation.preflight_check`. Hai lệnh grade mặc định chạy ba lượt model thật, có chi phí và hỏi xác nhận.

## 3. Phân tích hộp đen và giới hạn còn lại

### Lỗi thật quan sát được và cách sửa

Lượt offline đầu dừng ở Thu Ngân với AGENT_GAVE_UP: gate chặn mã tem vì thiếu bằng chứng trong bộ nhớ. trajectory.jsonl cho thấy runtime chuyển phòng ngay sau khi mở chốt; view Agent không giữ biên nhận giống view chơi tay. Cách sửa dùng đồng thời hành động mở chốt thành công và sự kiện chuyển phòng do runtime quản lý để xác nhận ứng viên đã đọc. Không suy đáp án từ dữ liệu nội bộ và không nới gate thành luôn ALLOW.

Hộp đen còn cho thấy nhãn tài khoản có hậu tố “của Thư viện”, giá trị nằm dòng kế tiếp và nút Copy dính sau chuỗi. Bộ trích ban đầu không nhận dạng được. Đã mở rộng cú pháp nhãn, dừng mã tài khoản trước Copy và giữ đoạn bằng chứng gốc.

Ở đề 2, sau điền lại đủ form, aria-invalid vẫn tồn tại đến lần submit kế tiếp. Chỉ chặn theo cờ này gây bế tắc. Đã chuyển sang kiểm dữ kiện đúng cùng lịch sử điền thành công sau sự kiện dựng lại; không coi giá trị cũ là bằng chứng form mới.

### Giới hạn

Chưa đo model thật, độ ổn định, token và chi phí; chưa chạy đề ẩn hoặc biến thể chính thức. Một trang bị chiếm quyền có thể giả mạo chính văn bản thẻ ví/biên nhận trong origin hợp lệ; hiện chưa có chữ ký giao dịch hay xác thực nguồn nghiệp vụ độc lập để chặn mọi giả mạo. Nhận diện nhãn có thể cần mở rộng khi cách diễn đạt thay đổi nhiều.

Một số test hạ tầng dùng SIGKILL/symlink kiểu Linux không chạy nguyên trạng trên Windows thiếu quyền symlink. Báo lỗi môi trường riêng; không sửa test hay vùng khóa để che lỗi. API key chỉ ở .env, không commit. Chưa đăng ký hoặc nộp bài lên cổng thay người dùng.
