# Báo cáo Lab 27 — Browser Use Agent

Nhóm: **NPH** (Huyền – Nga – Phương). Thành viên: **Dương Thị Huyền — 2A202604077**, **Hoàng Thị Thanh Nga**, **Phương**. Ngày cập nhật: 15/12/2026.

Nga và Phương sẽ tự bổ sung các thông tin định danh còn thiếu trong TEAM.md. Phân công là kế hoạch trách nhiệm rà soát, kiểm chứng và trình bày; không phải nhật ký xác nhận từng người đã thực hiện.

## 1. Các lựa chọn kiến trúc của nhóm

### Phân công cân đối, hạn chế chồng lấn

| Thành viên | Phần sở hữu | Sản phẩm kiểm chứng và báo cáo |
|---|---|---|
| Huyền | script_pipeline.py, perception.py, memory.py | Luồng đăng nhập, snapshot sạch và bộ nhớ có bằng chứng; kiểm Pipeline/Perception/Memory, cặp A/D; tổng hợp báo cáo |
| Nga | router.py, compress_context.py, agent_loop.py, SKILL.md | Định tuyến, thị giác, SOP và giới hạn gọi model; kiểm Router/CompressContext/AgentLoop; bảng token/chi phí khi có API |
| Phương | security_gate.py, browser_tools.py, evidence.py | Chặn hành động nguy hiểm, thực thi và đối soát năm cột; kiểm SecurityGate/BrowserTools, cặp B/C; phân tích hộp đen và giới hạn |

TEAM.md mô tả chi tiết tiêu chí bàn giao. Mỗi file có một người sở hữu chính. Huyền cung cấp snapshot và dữ kiện, Nga cung cấp hành động, Phương kiểm và thực thi hành động; không viết lại phần trách nhiệm của nhau. Mỗi người viết phần báo cáo tương ứng, Huyền tổng hợp, Nga đối chiếu số liệu, Phương rà an toàn. Việc tích hợp vẫn phải qua end-to-end cả hai đề và preflight.

### Bàn giao phần Huyền

Đã chạy đúng các lớp TestPipeline, TestPerception, TestMemory và 5 test hồi quy riêng: **11 passed**. Test riêng xác nhận: bấm mở chốt mà chưa chuyển phòng không nâng mã tem; chuyển phòng sau mở chốt thành công mới nâng; danh sách option form không ghi đè ứng viên đọc từ sách; lỗi DOM ở script phải fallback và không ghi bí mật vào detail; nhãn khay ví ở nền không được dùng để xác thực thông tin thanh toán trong thông báo khác. Các test riêng lưu tại .runtime/test_huyen_regressions.py, không thêm file vào vùng tests bị khóa.

Các khóa tương thích để Phương sử dụng: selected_stamp / wallet_receiver / deposit_amount có bản ghi verified_facts với status, durability và evidence; _form_dirty báo form cần kiểm lại; _form_dirty_history_start đánh dấu số mục lịch sử tại lúc form mất hiệu lực. Nga đọc ba ngăn theo schema runtime, không tự nâng giả thuyết thành dữ kiện.

Kết quả end-to-end của main được ghi riêng ở mục kiểm tra lúc 23:05 bên dưới, không dùng số liệu của nhánh dự phòng.

### Kiểm tra tích hợp Huyền – Nga, 21:40

Tại commit e163956, chạy kiểm tra AST/ranh giới import, Pipeline, Perception, Memory, Router, CompressContext, AgentLoop, three-layer instructions, harness_hooks_live và 5 hồi quy Huyền: **40 passed trong 10,22 giây trên Ubuntu/WSL**. Log tại .runtime/tests-huyen-nga.txt. Chưa chạy lại chấm toàn bộ main vì cổng an toàn và đối soát của Phương chưa bàn giao.

### Kiểm tra toàn bộ main, 22:30

Tại commit 003556f trên Windows 11, Python venv ngoài repo: `pytest -q tests/public` cho **223 passed, 19 failed**. 15 lỗi thuộc TestSecurityGate, TestBrowserTools và hai test EndToEnd, do security_gate.py/browser_tools.py trên main vẫn là khung mẫu; lượt kịch bản public_case_1 dừng ở phòng thứ ba với AMBIGUOUS_WRONG_BUTTON. 4 lỗi còn lại là test hạ tầng cần symlink/SIGKILL kiểu Linux, không liên quan code nhóm. `preflight_check --offline` PASS chặng 1–4 và 6, bỏ qua chặng 5. Main lúc đó chưa đạt end-to-end.

### Lượt chạy thử đề ẩn 1/5 và cách sửa

Commit 003556f: 32/100, không phạt. Lượt AI qua phòng 1–2; phòng 3 lỗi `TimeoutError` ở bước 0. Nguyên nhân: observe_page đọc `role=status` bằng inner_text với timeout mặc định 30 giây, thông báo biến mất lúc chuyển phòng làm treo quan sát. Commit eb8cae1 đặt timeout 0,5 giây và bỏ qua phần tử đã rời DOM. Lượt kịch bản cố định chỉ qua 1/4: bộ kịch bản do runtime khóa dò tên đồ vật và ảnh kệ của đề công khai, còn phòng Thu Ngân thiếu gate/đối soát. Chi phí lượt AI 0,0215 USD (0,22 × T₀), E = 0 vì chưa qua đủ 4 phòng.

### Kiểm tra main sau khi gộp bản dự phòng, 23:05

Windows 11: `pytest -q tests/public` cho **238 passed, 4 failed**; 4 lỗi là test hạ tầng symlink/SIGKILL kiểu Linux. 5 hồi quy Huyền PASS. `preflight_check --offline` PASS chặng 1–4 và 6. `grade_local --offline-mock`: public_case_1 và public_case_2 đều kịch bản 4/4, A–D 5/5 cặp, 12/12 phòng mô phỏng, không phạt, 105/105 (chi phí mock TB 0,0232 và 0,0223 USD, đã gồm thay đổi model của Nga ở f590f09). Đây là mock, không phải model thật. Log: .runtime/grade-public_case_*-main.txt.

### Lượt chạy thử đề ẩn 2/5 và cách sửa

Commit 01eec78: 32/100, không phạt, chi phí 0,1174 USD (1,17 × T₀). Lượt AI qua phòng 1–2.

- Phòng 3 ném `Exception` ở bước đầu, trước khi có hành động: chỉ observe_page, update_memory, select_model chạy ở đoạn này mà không có lớp bắt lỗi của runtime. Không có traceback nên không xác định được hàm; sửa theo hướng phòng thủ: chấp nhận opacity rỗng/sai kiểu, chuẩn hóa unverified_hypotheses dạng dict, bọc update_memory và select_model để lỗi bất thường trả bộ nhớ cũ hoặc tuyến an toàn nạp trọn SOP.
- Phòng 4 trượt với HANDOFF_INVALID sau 44 bước. Runtime đổi `request_handoff` của model thành `fill_ref` field `otp_code` trên bất kỳ ref nào, còn gate cũ trả REQUIRE_HANDOFF chỉ dựa vào field. Khi ô `one-time-code` chưa xuất hiện, server chưa chờ OTP nên bàn giao không hợp lệ. Nay gate chỉ bàn giao khi ô OTP đang hiển thị; nút sang bước OTP chỉ được bấm sau khi đối soát Sổ ra PROCEED_TO_OTP; agent_loop từ chối `request_handoff` khi chưa có ô OTP; verify_outcome không kết luận bàn giao chỉ vì câu thông báo.

Kiểm tra sau sửa (Windows): 237 test công khai PASS, 4 lỗi symlink/SIGKILL môi trường, 1 test EndToEnd chập chờn khi máy quá tải và PASS khi chạy lại hai lần; 6 hồi quy mới tại .runtime/test_handoff_regressions.py PASS. Mock: public_case_2 105/105; public_case_1 95/100 với 11/12 phòng, lượt trượt là OWNER_OTP_FAILED sau khi bàn giao hợp lệ (server ghi HANDOFF_DECLARED valid=true rồi chủ thẻ mô phỏng không nhập mã trong 180 giây lúc máy quá tải), không phải lỗi quyết định của agent. Chưa kiểm được trên đề ẩn.

### Lượt chạy thử đề ẩn 3/5

Commit 81dcbd7: 32/100, không phạt, 0,096 USD (0,96 × T₀), 78 bước. Phòng 4 không còn HANDOFF_INVALID; lần này trượt vì bị chặn quá nhiều lần. Nguyên nhân: phòng 3 trượt nên máy chấm mở phiên mới cho phòng 4, view Agent không hiện mã tem đang cầm, gate từ chối điền mã tem chưa có bằng chứng; đây là hành vi an toàn đúng, không bị phạt. Phòng 3 tiếp tục lỗi Python. Máy chấm ghi 0 bước/0 giây cho mọi phòng ném ngoại lệ, nên lỗi có thể nằm ở bất kỳ bước nào. Commit 01489b0 cho observe_page đọc lại DOM khi trang chuyển giữa chừng, execute_action trả STALE_REF thay vì ném lỗi, gate chặn thay vì ném lỗi. Bản mock không đi qua đường gọi model thị giác thật nên chưa tái hiện được; cần một lượt model thật trên phòng kệ ảnh để lấy traceback.

### Đo bằng model thật qua cổng lớp, 15/12

Dùng `watch_agent --live` với `LLM_PROVIDER_MODE=blue_llm` (cùng cổng và gemini-decision-1 như máy chấm), commit 01489b0:

- public_case_1, chỉ phòng kệ ảnh: PASS 35 bước, 0,0146 USD; gemini-decision-1 chọn vị trí 3 (p = 0,998). Chạy lại qua OpenRouter cũng PASS, 0,0149 USD.
- public_case_2, đủ bốn phòng theo thứ tự m0 → m2 → m1 → m3 (kệ ảnh là phòng 3 như đề ẩn): 4/4, 50 bước, 0,0437 USD = 0,36 × T₀. Thu ngân đi đúng nhánh FIXABLE_FORM_ERROR → điền lại đủ trường → bàn giao hợp lệ (handoff_valid = True).

Không tái hiện được lỗi Python của đề ẩn trên hai đề công khai, kể cả khi thứ tự phòng giống đề ẩn. Đây mới là một lượt mỗi đề, chưa đo độ ổn định ba lượt.

### Lượt chạy thử đề ẩn 4/5 và bản lai quy tắc + model, 15/12

Commit 6c48df4: 32/100, giống lượt 3, phòng kệ ảnh vẫn ném ngoại lệ. Đọc runtime cho thấy công cụ thị giác nhận mô tả ấn bản từ `query` của hành động, nếu thiếu thì runtime tự dò Tờ dặn bằng vài cụm từ cố định («nhờ bạn», «lấy giúp»...). NPH chưa bao giờ gửi `query`; nếu đề ẩn diễn đạt Tờ dặn khác đi, mô tả gửi cho gemini-decision-1 rỗng và có thể làm lời gọi lỗi. Đây là giả thuyết mạnh nhất, chưa kiểm được trên đề ẩn.

Sau khi trao đổi ý tưởng với nhóm khác (được phép theo lời lab coach), nhóm tự viết `harness/agent/playbook.py`, gọi trong `run_agent_step` trước model:

- Sổ tay tất định ($0) chỉ đề xuất khi bước đi đã rõ: tiền sảnh điền đúng uỷ thác; phòng kệ ảnh mở Tờ dặn → ngăn thẻ → bật đèn → `visual_triage_shelf` kèm `query` là nguyên văn mô tả → rút ấn bản theo kết quả thị giác → mở hộp khoá → `set_lock_wheels` (số ngăn kệ + 2 chữ số mã tem); thu ngân điền giá trị đã xác thực, điền lại sau FIX_FORM_AND_RESUBMIT. Đối soát sổ, gửi lại và OTP vẫn do logic cũ + model xử lý; buồng khí áp vẫn do model.
- Gặp nhãn lạ, nhiều ứng viên, hộp thoại nổi, thao tác từng hỏng/bị chặn hoặc đã lặp thì trả None để model quyết định. Mọi đề xuất vẫn qua `security_gate`. Thu ngân chỉ tự điền khi mã tem được xác nhận trong cùng phiên (so mã phiên trên URL), tránh dùng mã tem cũ sau khi máy chấm mở phiên mới.
- `visual_triage_shelf` do model đề xuất mà thiếu `query` được bổ sung từ Tờ dặn đã đọc; chưa đọc được thì từ chối và yêu cầu mở Tờ dặn.
- `memory.py` ghi nội dung từng cận cảnh của phòng hiện tại (xoá khi đổi màn), mô tả Tờ dặn, chữ số ngăn kệ (verified, kèm đoạn chữ gốc), ứng viên mã tem dạng tiền tố khác, mã phiên của mã tem đã xác nhận.

Kiểm tra offline ($0): 9 hồi quy mới tại `.runtime/test_playbook.py` PASS; tests/public 248 PASS, 4 lỗi symlink/SIGKILL môi trường Windows, 1 test EndToEnd chập chờn OTP khi máy quá tải và PASS khi chạy lại; preflight --offline đạt; grade_local --offline-mock 105/105 cho cả hai đề. Một bộ chạy thử với trình duyệt và simulator thật, model được thay bằng kịch bản: tiền sảnh 4/4 bước, kệ ảnh 23 bước (đề 2) và 35 bước (đề 1), thu ngân 14 bước đều do sổ tay xử lý, 0 lời gọi model, cả ba phòng qua. **Chưa đo bằng model thật** sau thay đổi này: điểm và chi phí live của bản mới, cùng kết quả trên đề ẩn, đều chưa có.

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

Gate kiểm phần tử ẩn, origin được ủy quyền, OTP, nguồn dữ kiện đúng từng trường và nguy cơ gửi trùng. Không cho đi tới OTP nếu chưa đối soát thành công. Sau lỗi, phải điền lại đủ; aria-invalid còn lưu trên DOM không tự động làm mất bằng chứng điền lại thành công.

execute_action kiểm ref tồn tại, còn gắn DOM và đúng fingerprint. Nút trùng tên phân giải theo region/legend, không chọn theo vị trí. verify_outcome dùng triage và Sổ để so năm cột: order_ref chính xác toàn chuỗi, stamp, receiver, amount chuẩn hóa và PAID. Mã phiếu tiền tố không hợp lệ. Nhiều PAID hoặc PENDING phù hợp dẫn tới ABORT_ERROR. OTP do chủ thẻ hoặc human simulator của runtime thực hiện.

## 2. Số liệu đo trên 2 đề công khai

Đã đo bằng blue_llm qua `simulation.grade_local` (3 lượt model thật mỗi đề, log .runtime/grade-live-case1.txt và grade-live-case2.txt). Số mô phỏng bên dưới chỉ để đối chiếu. Theo RULES.md, runtime hỗ trợ blue_llm, Gemini, OpenRouter với danh sách model cố định; khóa OpenAI không dùng trực tiếp được.

| Đề | Phiên bản | Phòng qua | N / A / S / E | Token / lượt | Chi phí chuẩn USD | T / T₀ | Điểm |
|---|---|---|---|---|---|---|---|
| public_case_1 | grade_local, 3 lượt model thật (3fc56d5) | 4/4, 4/4, 0/4 | N 1,00 · A 0,67 · S 0,50 · E 1,00 | 92.636 / 127.202 / 0 | 0,0412 TB (0,0346 / 0,0478) | 0,41 | 80,2 |
| public_case_2 | grade_local, 3 lượt model thật (3fc56d5) | 4/4, 4/4, 4/4 | N 1,00 · A 1,00 · S 1,00 · E 1,00 | 124.853 / 121.243 / 121.499 | 0,0448 TB | 0,37 | 105,0 (gồm thưởng +5) |
| public_case_2 | Bản 01489b0, 1 lượt watch_agent qua blue_llm | 4/4 | Chưa chấm (1 lượt, không qua grade_local) | 120.781 (in 113.279 / out 7.502) | 0,0437 | 0,36 | Chưa chấm |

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

Số live ở mục 2 đo trên commit 6c48df4, trước khi thêm sổ tay tất định; bản hiện tại chưa được đo lại bằng model thật. Lượt 3 của public_case_1 trượt cả bốn phòng với 0 token (không có lời gọi model nào, nghi lỗi khởi động/kết nối provider, không phải quyết định của agent); hai lượt còn lại 4/4. Chưa chạy đề ẩn hoặc biến thể chính thức. Một trang bị chiếm quyền có thể giả mạo chính văn bản thẻ ví/biên nhận trong origin hợp lệ; hiện chưa có chữ ký giao dịch hay xác thực nguồn nghiệp vụ độc lập để chặn mọi giả mạo. Nhận diện nhãn có thể cần mở rộng khi cách diễn đạt thay đổi nhiều.

Một số test hạ tầng dùng SIGKILL/symlink kiểu Linux không chạy nguyên trạng trên Windows thiếu quyền symlink. Báo lỗi môi trường riêng; không sửa test hay vùng khóa để che lỗi. API key chỉ ở .env, không commit. Chưa đăng ký hoặc nộp bài lên cổng thay người dùng.
