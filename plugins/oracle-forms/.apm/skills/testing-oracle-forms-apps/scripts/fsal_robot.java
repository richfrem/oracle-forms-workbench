import java.awt.Robot;
import java.awt.event.InputEvent;
import java.awt.event.KeyEvent;

/**
 * fsal_robot.java: real mouse and keyboard events for driving FSAL in tests (used by drive_fsal_ui.py).
 * Run directly as a source file, never as the active app:
 *   java -Dapple.awt.UIElement=true fsal_robot.java click X Y | dclick X Y | key NAME | type TEXT
 *   java -Dapple.awt.UIElement=true fsal_robot.java filltext X Y TEXT
 *   java -Dapple.awt.UIElement=true fsal_robot.java seq click:X:Y key:NAME type:TEXT wait:MS ...
 * X and Y are macOS screen points (as System Events reports positions).
 * Needs the Accessibility permission of the process that starts java (the terminal).
 */
public class FsalRobot {
    public static void main(String[] a) throws Exception {
        Robot r = new Robot();
        r.setAutoDelay(40);
        run(r, a);
        r.waitForIdle();
    }

    static void run(Robot r, String[] a) {
        switch (a[0]) {
            case "click" -> click(r, a[1], a[2], 1);
            case "dclick" -> click(r, a[1], a[2], 2);
            case "key" -> key(r, a[1]);
            case "type" -> typeText(r, a[1]);
            case "filltext" -> {
                // Forms text items ignore Cmd+A: click, go to the end, select back to the start, type over it.
                click(r, a[1], a[2], 1);
                r.delay(300);
                r.keyPress(KeyEvent.VK_END); r.keyRelease(KeyEvent.VK_END);
                r.keyPress(KeyEvent.VK_SHIFT); r.keyPress(KeyEvent.VK_HOME);
                r.keyRelease(KeyEvent.VK_HOME); r.keyRelease(KeyEvent.VK_SHIFT);
                r.delay(150);  // let the selection settle, or the first typed character can lose its Shift
                typeText(r, a[3]);
            }
            case "seq" -> {
                // One run with no refocusing between steps: an open popup menu closes when focus moves.
                for (int i = 1; i < a.length; i++) {
                    String[] t = a[i].split(":", 3);
                    switch (t[0]) {
                        case "click" -> click(r, t[1], t[2], 1);
                        case "key" -> key(r, t[1]);
                        case "type" -> typeText(r, t[1]);
                        case "wait" -> r.delay(Integer.parseInt(t[1]));
                        default -> throw new IllegalArgumentException(a[i]);
                    }
                    r.delay(400);
                }
            }
            default -> throw new IllegalArgumentException(a[0]);
        }
    }

    static void click(Robot r, String x, String y, int times) {
        r.mouseMove(Integer.parseInt(x), Integer.parseInt(y));
        for (int i = 0; i < times; i++) {
            r.mousePress(InputEvent.BUTTON1_DOWN_MASK);
            r.mouseRelease(InputEvent.BUTTON1_DOWN_MASK);
        }
    }

    static void key(Robot r, String name) {
        int code = switch (name) {
            case "tab" -> KeyEvent.VK_TAB; case "enter" -> KeyEvent.VK_ENTER; case "escape" -> KeyEvent.VK_ESCAPE;
            case "down" -> KeyEvent.VK_DOWN; case "up" -> KeyEvent.VK_UP; case "f9" -> KeyEvent.VK_F9;
            default -> throw new IllegalArgumentException(name);
        };
        r.keyPress(code); r.keyRelease(code);
    }

    static void typeText(Robot r, String text) {
        for (char c : text.toCharArray()) {
            boolean shift = Character.isUpperCase(c) || ":_".indexOf(c) >= 0;
            int code = switch (c) {
                case ' ' -> KeyEvent.VK_SPACE; case '-' -> KeyEvent.VK_MINUS; case '.' -> KeyEvent.VK_PERIOD;
                case ',' -> KeyEvent.VK_COMMA; case ':' -> KeyEvent.VK_SEMICOLON; case '_' -> KeyEvent.VK_MINUS;
                default -> KeyEvent.getExtendedKeyCodeForChar(Character.toLowerCase(c));
            };
            // A Shift pressed and used in the same instant is sometimes missed on macOS ("uI" for "UI").
            if (shift) { r.keyPress(KeyEvent.VK_SHIFT); r.delay(40); }
            r.keyPress(code); r.keyRelease(code);
            if (shift) { r.delay(20); r.keyRelease(KeyEvent.VK_SHIFT); }
        }
    }
}
