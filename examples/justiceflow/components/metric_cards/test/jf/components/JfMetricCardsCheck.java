/*
 * JfMetricCardsCheck: standalone headless assertions for JfMetricCardsPainter.
 *
 * Purpose:        Verifies empty state, session clear, max-6 cap, plain-text HTML handling,
 *                 hit-testing (exact card_key or null), and describe() without Oracle Forms.
 * Usage:          java -Djava.awt.headless=true -cp classes:test_classes jf.components.JfMetricCardsCheck
 */
package jf.components;

import java.awt.Graphics2D;
import java.awt.image.BufferedImage;

/** Standalone headless unit check for JfMetricCardsPainter. */
public final class JfMetricCardsCheck {

    private static int passed = 0;

    private JfMetricCardsCheck() {
    }

    public static void main(String[] args) {
        testEmptyState();
        testSessionClear();
        testMaxSixCap();
        testHtmlLiteralPlainText();
        testHitTesting();
        testDescribeAndSelection();
        System.out.println("PASS: JfMetricCardsCheck (" + passed + " checks passed)");
    }

    private static void testEmptyState() {
        JfMetricCardsPainter p = new JfMetricCardsPainter();
        check(p.count() == 0, "initial count should be 0");
        check("No metrics available".equals(p.describe()), "empty describe should be 'No metrics available'");
        check(p.keyAt(100, 50, 900, 100) == null, "empty keyAt must return null");
        renderSmoke(p, 900, 100);
    }

    private static void testSessionClear() {
        JfMetricCardsPainter p = new JfMetricCardsPainter();
        p.setCards("3~Allegations~ALLEGATIONS|12~Documents~DOCUMENTS");
        p.setSelectedKey("ALLEGATIONS");
        check(p.count() == 2, "expected 2 cards before clear");
        p.setCards("");
        p.setSelectedKey("");
        check(p.count() == 0, "expected 0 cards after session clear");
        check("No metrics available".equals(p.describe()), "cleared describe must show empty state");
        check(p.keyAt(150, 50, 900, 100) == null, "cleared keyAt must return null");
    }

    private static void testMaxSixCap() {
        JfMetricCardsPainter p = new JfMetricCardsPainter();
        p.setCards("1~A~K1|2~B~K2|3~C~K3|4~D~K4|5~E~K5|6~F~K6|7~G~K7|8~H~K8");
        check(p.count() == 6, "cards must be capped at 6, got " + p.count());
        check(!p.describe().contains("G: 7"), "7th card must not appear in describe()");
        renderSmoke(p, 900, 100);
    }

    private static void testHtmlLiteralPlainText() {
        JfMetricCardsPainter p = new JfMetricCardsPainter();
        String literal = "<b>Alert</b>";
        p.setCards("9~" + literal + "~HTML_KEY");
        check(p.count() == 1, "HTML literal card count should be 1");
        check(p.describe().contains(literal), "HTML literal must remain verbatim plain text in describe()");
        renderSmoke(p, 900, 100);
    }

    private static void testHitTesting() {
        JfMetricCardsPainter p = new JfMetricCardsPainter();
        p.setCards("3~Allegations~ALLEGATIONS|12~Documents~DOCUMENTS|2~Open tasks~TASKS");
        check("ALLEGATIONS".equals(p.keyAt(100, 50, 900, 100)), "first card hit should return ALLEGATIONS");
        check("DOCUMENTS".equals(p.keyAt(450, 50, 900, 100)), "middle card hit should return DOCUMENTS");
        check("TASKS".equals(p.keyAt(780, 50, 900, 100)), "third card hit should return TASKS");
        check(p.keyAt(2, 50, 900, 100) == null, "left outer margin should return null");
        check(p.keyAt(898, 50, 900, 100) == null, "right outer margin should return null");
        check(p.keyAt(100, 2, 900, 100) == null, "top outer margin should return null");
        check(p.keyAt(100, 98, 900, 100) == null, "bottom outer margin should return null");
    }

    private static void testDescribeAndSelection() {
        JfMetricCardsPainter p = new JfMetricCardsPainter();
        p.setCards("3~Allegations~ALLEGATIONS|12~Documents~DOCUMENTS|2~Open tasks~TASKS");
        p.setSelectedKey("DOCUMENTS");
        String d = p.describe();
        check("Allegations: 3; Documents: 12 (selected); Open tasks: 2".equals(d),
                "unexpected describe(): " + d);
        renderSmoke(p, 900, 100);
    }

    private static void renderSmoke(JfMetricCardsPainter p, int w, int h) {
        BufferedImage img = new BufferedImage(w, h, BufferedImage.TYPE_INT_RGB);
        Graphics2D g = img.createGraphics();
        p.paint(g, w, h);
        g.dispose();
        check(img.getWidth() == w && img.getHeight() == h, "renderSmoke size mismatch");
    }

    private static void check(boolean cond, String msg) {
        if (!cond) {
            throw new AssertionError("FAIL: " + msg);
        }
        passed++;
    }
}
