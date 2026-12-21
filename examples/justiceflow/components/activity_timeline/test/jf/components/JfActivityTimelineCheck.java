/*
 * JfActivityTimelineCheck
 *
 * Purpose:        Standalone headless assertion suite for JfActivityTimelinePainter.
 *                 Kept under test/ so build_component.py does not bundle it into the runtime jar.
 */
package jf.components;

import java.awt.Font;
import java.awt.FontMetrics;
import java.awt.Graphics2D;
import java.awt.image.BufferedImage;

/** Standalone assertion checks for {@link JfActivityTimelinePainter}. */
public final class JfActivityTimelineCheck {

    private static int passed = 0;

    private JfActivityTimelineCheck() {
    }

    public static void main(String[] args) {
        testEmptyState();
        testSessionClear();
        testMaxItemsCap();
        testLongSummaryTruncation();
        testHitTestingAndSelection();
        testNoHtmlRendering();
        testScrollOffset();
        System.out.println("PASS  JfActivityTimelineCheck: " + passed + " assertions passed");
    }

    private static void testEmptyState() {
        JfActivityTimelinePainter p = new JfActivityTimelinePainter();
        check(p.getItemCount() == 0, "empty painter has 0 items");
        check(p.describe().contains(JfActivityTimelinePainter.EMPTY_MESSAGE),
                "empty describe contains exact empty message");
        check(p.eventIdAt(100, 80, 520, 220) == null,
                "empty hit-test returns null");
    }

    private static void testSessionClear() {
        JfActivityTimelinePainter p = new JfActivityTimelinePainter();
        p.setItems("EVT-1~2026-12-20 09:00~userA~INTAKE~Opened|EVT-2~2026-12-20 10:00~userB~REVIEW~Checked");
        p.setSelectedId("EVT-2");
        p.scrollBy(1);
        check(p.getItemCount() == 2, "populated has 2 items");
        check("EVT-2".equals(p.getSelectedId()), "selected ID set");

        p.setItems("");
        check(p.getItemCount() == 0, "ITEMS=\"\" clears all items");
        check("".equals(p.getSelectedId()), "ITEMS=\"\" clears selected ID");
        check(p.getScrollOffset() == 0, "ITEMS=\"\" resets scroll offset");
        check(p.describe().contains(JfActivityTimelinePainter.EMPTY_MESSAGE),
                "cleared describe shows empty message");
        check(p.eventIdAt(100, 60, 520, 220) == null,
                "cleared hit-test returns null");
    }

    private static void testMaxItemsCap() {
        StringBuilder sb = new StringBuilder();
        for (int i = 1; i <= 65; i++) {
            if (i > 1) {
                sb.append('|');
            }
            sb.append("EVT-").append(i)
              .append("~2026-12-20 09:").append(String.format("%02d", i % 60))
              .append("~actor~CAT~Summary item ").append(i);
        }
        JfActivityTimelinePainter p = new JfActivityTimelinePainter();
        p.setItems(sb.toString());
        check(p.getItemCount() == JfActivityTimelinePainter.MAX_ITEMS,
                "65 items capped at " + JfActivityTimelinePainter.MAX_ITEMS);
        check("EVT-1".equals(p.getItems().get(0).getEventId()), "first kept item is EVT-1");
        check("EVT-50".equals(p.getItems().get(49).getEventId()), "last kept item is EVT-50");
    }

    private static void testLongSummaryTruncation() {
        BufferedImage img = new BufferedImage(320, 120, BufferedImage.TYPE_INT_RGB);
        Graphics2D g = img.createGraphics();
        FontMetrics fm = g.getFontMetrics(new Font("SansSerif", Font.PLAIN, 12));
        String longText = "This is a very long activity summary that definitely exceeds a narrow card width and must be truncated cleanly with an ellipsis.";
        String truncated = JfActivityTimelinePainter.truncate(longText, fm, 180);
        check(truncated.endsWith("..."), "long summary truncated with ellipsis");
        check(fm.stringWidth(truncated) <= 180, "truncated summary fits within max width");
        g.dispose();
    }

    private static void testHitTestingAndSelection() {
        JfActivityTimelinePainter p = new JfActivityTimelinePainter();
        p.setTitle("Activity Timeline");
        p.setItems(
            "EVT-10~2026-12-20 09:00~a~INTAKE~First|" +
            "EVT-20~2026-12-20 10:00~b~REVIEW~Second|" +
            "EVT-30~2026-12-20 11:00~c~COURT~Third"
        );
        // Header area -> null
        check(p.eventIdAt(100, 10, 520, 260) == null, "header click returns null");
        // Row 1 (bodyTop = 36, row height = 54) -> y=50
        check("EVT-10".equals(p.eventIdAt(100, 50, 520, 260)), "row 1 hit-test returns EVT-10");
        // Gap between row 1 and row 2 (36 + 54 = 90..95) -> null
        check(p.eventIdAt(100, 92, 520, 260) == null, "row gap click returns null");
        // Row 2 (starts at 96) -> y=120
        check("EVT-20".equals(p.eventIdAt(100, 120, 520, 260)), "row 2 hit-test returns EVT-20");
        // Row 3 (starts at 156) -> y=180
        check("EVT-30".equals(p.eventIdAt(100, 180, 520, 260)), "row 3 hit-test returns EVT-30");
        // Outside width -> null
        check(p.eventIdAt(-5, 50, 520, 260) == null, "negative x returns null");
        check(p.eventIdAt(525, 50, 520, 260) == null, "x beyond width returns null");
        // Action code lookup
        check("REVIEW".equals(p.actionCodeFor("EVT-20")), "actionCodeFor returns REVIEW");
        check("".equals(p.actionCodeFor("NO-SUCH")), "actionCodeFor unknown returns empty");

        // Paint smoke check
        BufferedImage img = new BufferedImage(520, 260, BufferedImage.TYPE_INT_RGB);
        Graphics2D g = img.createGraphics();
        p.setSelectedId("EVT-20");
        p.paint(g, 520, 260);
        g.dispose();
        check(p.describe().contains("EVT-20 REVIEW Second [selected]"),
                "describe marks selected item");
    }

    private static void testNoHtmlRendering() {
        String htmlPayload = "<b>alert</b> <script>x()</script>";
        JfActivityTimelinePainter p = new JfActivityTimelinePainter();
        p.setItems("EVT-HTML~2026-12-20 12:00~user~NOTE~" + htmlPayload);
        String summary = p.getItems().get(0).getSummary();
        check(htmlPayload.equals(summary), "HTML-like text preserved literally as plain text");
        check(p.describe().contains(htmlPayload), "describe preserves HTML-like text literally");
    }

    private static void testScrollOffset() {
        JfActivityTimelinePainter p = new JfActivityTimelinePainter();
        p.setTitle("Activity Timeline");
        p.setItems(
            "EVT-1~2026-12-20 09:00~a~INTAKE~One|" +
            "EVT-2~2026-12-20 10:00~b~REVIEW~Two|" +
            "EVT-3~2026-12-20 11:00~c~COURT~Three"
        );
        p.scrollBy(1);
        check(p.getScrollOffset() == 1, "scrollOffset advances to 1");
        check("EVT-2".equals(p.eventIdAt(100, 50, 520, 260)), "row 1 after scroll hits EVT-2");
        p.scrollBy(-5);
        check(p.getScrollOffset() == 0, "scrollOffset clamps at 0");
        p.scrollBy(99);
        check(p.getScrollOffset() == 2, "scrollOffset clamps at last item index");
    }

    private static void check(boolean cond, String label) {
        if (!cond) {
            throw new AssertionError("FAIL  " + label);
        }
        passed++;
    }
}
