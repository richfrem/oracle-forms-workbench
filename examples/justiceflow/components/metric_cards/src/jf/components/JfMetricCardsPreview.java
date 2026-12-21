/*
 * JfMetricCardsPreview: renders JfMetricCards headless to a PNG without Oracle Forms.
 *
 * Purpose:        Lets developers and tests visually inspect metric card rows before deployment.
 * Key inputs:     Compiled classes on the classpath; java.awt.headless=true.
 * Usage:          java -Djava.awt.headless=true -cp classes jf.components.JfMetricCardsPreview out.png W H "cards;selected" ...
 * Index:          main
 */
package jf.components;

import java.awt.Color;
import java.awt.Graphics2D;
import java.awt.image.BufferedImage;
import java.io.File;
import javax.imageio.ImageIO;

/** Command-line PNG renderer for JfMetricCards. */
public final class JfMetricCardsPreview {

    private JfMetricCardsPreview() {
    }

    /** Draws each case row stacked vertically and writes the PNG; exits 2 on bad arguments. */
    public static void main(String[] args) throws Exception {
        if (args.length < 4) {
            System.err.println("usage: OUT.png WIDTH HEIGHT \"count~label~key|...;selectedKey\" ...");
            System.exit(2);
        }
        int w = Integer.parseInt(args[1]), h = Integer.parseInt(args[2]), pad = 12, rows = args.length - 3;
        BufferedImage img = new BufferedImage(w + 2 * pad, rows * (h + pad) + pad, BufferedImage.TYPE_INT_RGB);
        Graphics2D g = img.createGraphics();
        g.setColor(Color.WHITE);
        g.fillRect(0, 0, img.getWidth(), img.getHeight());
        for (int r = 0; r < rows; r++) {
            String[] c = args[3 + r].split(";", 2);
            JfMetricCardsPainter p = new JfMetricCardsPainter();
            p.setCards(c[0]);
            p.setSelectedKey(c.length > 1 ? c[1] : "");
            Graphics2D row = (Graphics2D) g.create(pad, pad + r * (h + pad), w, h);
            p.paint(row, w, h);
            row.dispose();
            System.out.println("row " + (r + 1) + ": " + p.describe());
        }
        g.dispose();
        ImageIO.write(img, "png", new File(args[0]));
        System.out.println("wrote " + args[0]);
    }
}
