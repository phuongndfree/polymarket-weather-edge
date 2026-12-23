# Autonomous Vision Discovery Lab (AVDL) v0.1.1

Bộ quy tắc + Goal + mẫu cấu hình cho Codex nghiên cứu ảnh 2D/3D. Đây là thiết kế nghiên cứu, **không phải framework đã có runner tự động hay kết quả thực nghiệm**. Không có tuyên bố các ví dụ dưới đây là phương pháp mới chưa từng được công bố.

## Cách áp dụng
1. Giải nén vào một thư mục dự án thử nghiệm hoặc repo mới. Nếu repo đã có AGENTS.md, tích hợp các quy tắc không xung đột thay vì ghi đè.
2. Điền PROBLEM_SPEC.yaml: dataset, task, metric, benchmark, split, biến đổi hình học, ngân sách. Không cần giả định SOTA nếu chưa xác minh.
3. Dùng Codex trên laptop, yêu cầu audit dự án và kiểm tra cấu hình. Dán nội dung Goal trong GOAL_PROMPT.md hoặc dùng Goal mode với tham chiếu đến file này. Dùng các prompt theo dõi từ xa ở cuối file.
4. Codex phải triển khai runner/evaluator và kiểm thử nếu chưa có. Cho phép một đợt 12 giờ ban đầu, sau đó review chi phí và trạng thái. Dừng an toàn nếu không thể giám sát.
5. Đọc RESEARCH_MEMORY.md; thiết lập research_memory.shared_root nếu muốn tích lũy qua các repo (chỉ sử dụng đường dẫn anh có quyền ghi). Nếu để null, bộ nhớ ở trong từng dự án. Không ghi đè kho memory có sẵn khi nâng phiên bản.
6. Chỉ sau khi chọn ứng viên từ development/confirmation và đóng băng cấu hình mới chạy final test theo protocol. Không điều chỉnh dựa trên test.

## Bổ sung v0.1.1: Cumulative Research Intelligence (CRI)
- Tích lũy không chỉ kết quả tốt mà còn cả quy trình ra quyết định, lỗi, phương pháp chẩn đoán, negative results, toán tử và script tái sử dụng.
- Có 2 vùng: research/ giữ chứng cứ từng case; memory/ hoặc shared_root đã cấp quyền giữ thẻ tri thức cô đọng và playbook.
- Đọc INDEX.md trước, tải tối đa khoảng 5 thẻ phù hợp, kiểm tra điều kiện áp dụng, giữ ít nhất 30% ngân sách khám phá mới theo mặc định. Các con số là điểm khởi đầu có thể điều chỉnh.
- Sau mỗi batch đáng kể và cuối case: lưu trạng thái, chắt lọc bài học, chỉ nâng cấp thành playbook chuẩn khi có bằng chứng phù hợp, bảo toàn các phiên bản và counterexample.
- Các thẻ mẫu là template trống, không chứa kết quả thực nghiệm. Chưa có memory engine/retrieval code, chưa có số đo tiết kiệm token. V0.1.1 là specification để Codex triển khai dần trong V0.2+.
- Tái sử dụng kỹ năng qua repo yêu cầu cấu hình cùng kho memory và quyền truy cập; không tự động thay đổi system instructions hay huấn luyện lại trọng số model.

## Hai bài toán minh họa cho first-principles discovery
### 2D: segmentation các cấu trúc mỏng
Quan sát giả định cần kiểm chứng: mask mất liên thông tại vùng hẹp, trong khi Dice cao. Không vội kết luận là do downsampling. Tạo tập stress có hình dạng, độ dày, nhiễu và độ tương phản điều khiển được; phân tích lỗi theo bề rộng. Kiểm tra các nguyên nhân cạnh tranh: sampling, loss, context, label noise.
Giả thuyết minh họa: một update cục bộ hướng theo cấu trúc có thể bảo tồn liên thông mà không tăng false-positive bridges. Tìm toán tử cập nhật tối thiểu từ gradient/định hướng cục bộ và confidence; ràng buộc số tham số. So sánh với operator tắt, baseline khớp chi phí, phương pháp topology-aware gần nhất, dự đoán phản chứng (hai đường thật sự tách biệt). Metric: Dice/IoU và metric liên thông/boundary phù hợp; kiểm tra false bridges. Không tuyên bố novelty trước prior-art audit.
### 3D: surface reconstruction từ point cloud không đều
Quan sát giả định: vùng mật độ thấp hoặc cong cao bị làm trơn quá mức. Phân tách giả thuyết về nhiễu, mật độ, curvature và occlusion bằng dữ liệu synthetic có kiểm soát nhưng chỉ dùng để chẩn đoán, rồi xác minh trên dữ liệu thực.
Giả thuyết minh họa: cập nhật neighborhood theo uncertainty và hình học tiếp tuyến có thể xử lý mật độ thay đổi tốt hơn KNN Euclidean cố định; so sánh với variable-radius, density compensation, phép chuẩn hóa tương đương và baseline cùng ngân sách. Đảm bảo coordinate/permutation conventions, test rotation/translation theo yêu cầu task, đánh giá Chamfer/F-score, normal consistency, lỗi phần hiếm và chi phí với ngưỡng/đơn vị cố định. Hidden surfaces có thể không nhận dạng được từ observations; không diễn giải suy đoán thành quan sát.

## Tài liệu định hướng (không phải xác nhận tính mới)
- FunSearch (DeepMind, 2023): https://deepmind.google/blog/funsearch-making-new-discoveries-in-mathematical-sciences-using-large-language-models/
- AlphaEvolve (DeepMind, 2025): https://deepmind.google/blog/alphaevolve-a-gemini-powered-coding-agent-for-designing-advanced-algorithms/
- Bronstein et al., Geometric Deep Learning (2021): https://arxiv.org/abs/2104.13478
- The AI Scientist (2024): https://arxiv.org/abs/2408.06292
- Why LLMs Aren't Scientists Yet (2026, preprint): https://arxiv.org/abs/2601.03315
- Codex goal mode: https://learn.chatgpt.com/docs/long-running-work
