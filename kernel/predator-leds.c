#include <linux/acpi.h>
#include <linux/cleanup.h>
#include <linux/fs.h>
#include <linux/miscdevice.h>
#include <linux/module.h>
#include <linux/mutex.h>
#include <linux/slab.h>
#include <linux/uaccess.h>
#include <linux/unaligned.h>
#include <linux/wmi.h>

#undef pr_fmt
#define pr_fmt(fmt) KBUILD_MODNAME ": " fmt

#define ACER_GAMING_GUID "7A4DDFE7-5B5D-40B4-8595-4408E0CC7F56"
#define BRIGHTNESS_MAX 100
#define SPEED_MIN 1
#define SPEED_MAX 5
#define INFINITY_MIRROR_ZONE_COUNT 7

enum acer_gaming_method {
  ACER_SET_GAMING_LED = 2,
  ACER_SET_GAMING_RGB_KB = 6,
  ACER_SET_GAMING_LED_BEHAVIOR = 10,
  ACER_SET_GAMING_LED_COLOR = 12,
  ACER_SET_GAMING_KB_BACKLIGHT = 20,
};

static DEFINE_MUTEX(wmi_mutex);

/* ----------------------------- Firmware calls ----------------------------- */
static int acer_gaming_call(u32 method_id, const void* in, size_t in_len) {
  struct acpi_buffer input = {in_len, (void*)in};
  struct acpi_buffer output = {ACPI_ALLOCATE_BUFFER, NULL};
  acpi_status status = wmi_evaluate_method(ACER_GAMING_GUID, 0, method_id, &input, &output);
  if (ACPI_FAILURE(status)) {
    pr_err("WMI method %u failed (%s)\n", method_id, acpi_format_exception(status));
    return -EIO;
  }

  int ret = 0;
  u64 result;
  union acpi_object* obj = output.pointer;
  if (obj && obj->type == ACPI_TYPE_INTEGER) {
    result = obj->integer.value;
  } else if (obj && obj->type == ACPI_TYPE_BUFFER && obj->buffer.length == sizeof(u32)) {
    result = get_unaligned_le32(obj->buffer.pointer);
  } else if (obj && obj->type == ACPI_TYPE_BUFFER && obj->buffer.length == sizeof(u64)) {
    result = get_unaligned_le64(obj->buffer.pointer);
  } else {
    pr_err(
      "WMI method %u sent an unexpected reply (type %d)\n",
      method_id,
      obj ? (int)obj->type : -1
    );
    ret = -EIO;
    goto out;
  }

  if (result) {
    pr_err("WMI method %u returned error 0x%llx\n", method_id, result);
    ret = -EIO;
  }

out:
  kfree(output.pointer);
  return ret;
}

/* ------------------------------- Base logo -------------------------------- */
enum base_logo_effect {
  BASE_LOGO_STATIC = 0x01,
  BASE_LOGO_BREATHING = 0x03,
  BASE_LOGO_NEON = 0x04,
};

struct base_logo_state {
  u8 effect;
  u8 r, g, b;
  u8 brightness;
  u8 speed;
};

static bool base_logo_valid(const struct base_logo_state* s) {
  if (s->brightness > BRIGHTNESS_MAX) {
    return false;
  }

  if (s->speed < SPEED_MIN || s->speed > SPEED_MAX) {
    return false;
  }

  switch (s->effect) {
    case BASE_LOGO_STATIC:
      return s->speed == SPEED_MIN;
    case BASE_LOGO_BREATHING:
      return true;
    case BASE_LOGO_NEON:
      return !s->r && !s->g && !s->b;
    default:
      return false;
  }
}

static int base_logo_apply(const struct base_logo_state* s) {
  const u8 color[8] = {0x01, s->r, s->g, s->b, s->brightness, s->speed};
  const u8 behavior[8] = {0x01, 0x00, s->effect};
  int ret;

  guard(mutex)(&wmi_mutex);

  ret = acer_gaming_call(ACER_SET_GAMING_LED_COLOR, color, sizeof(color));
  if (ret) {
    return ret;
  }

  return acer_gaming_call(ACER_SET_GAMING_LED_BEHAVIOR, behavior, sizeof(behavior));
}

static ssize_t
base_logo_write(struct file* file, const char __user* buf, size_t len, loff_t* ppos) {
  struct base_logo_state state;
  int ret;

  if (len != sizeof(state)) {
    return -EINVAL;
  }

  if (copy_from_user(&state, buf, sizeof(state))) {
    return -EFAULT;
  }

  if (!base_logo_valid(&state)) {
    return -EINVAL;
  }

  ret = base_logo_apply(&state);
  return ret ? ret : len;
}

static const struct file_operations base_logo_fops = {
  .owner = THIS_MODULE,
  .write = base_logo_write,
};

static struct miscdevice base_logo_dev = {
  .minor = MISC_DYNAMIC_MINOR,
  .name = "predator-base-logo",
  .fops = &base_logo_fops,
  .mode = 0222,
};

/* ---------------------------- Infinity mirror ----------------------------- */
enum infinity_mirror_effect {
  INFINITY_MIRROR_STATIC = 0x00,
  INFINITY_MIRROR_BREATHING = 0x01,
  INFINITY_MIRROR_NEON = 0x02,
  INFINITY_MIRROR_WAVE = 0x03,
  INFINITY_MIRROR_SNAKE = 0x09,
  INFINITY_MIRROR_LIGHTNING = 0x0a,
  INFINITY_MIRROR_STACK = 0x0b,
  INFINITY_MIRROR_MOTION_POINT = 0x0c,
  INFINITY_MIRROR_ZOOM = 0x0d,
};

enum infinity_mirror_direction {
  INFINITY_MIRROR_RIGHT = 0x01,
  INFINITY_MIRROR_LEFT = 0x02,
};

struct infinity_mirror_state {
  u8 effect;
  u8 brightness;
  u8 speed;
  u8 direction;
  u8 colors[INFINITY_MIRROR_ZONE_COUNT][3];
};

static bool infinity_mirror_valid(const struct infinity_mirror_state* s) {
  if (s->brightness > BRIGHTNESS_MAX) {
    return false;
  }

  if (s->effect == INFINITY_MIRROR_STATIC) {
    return !s->speed && !s->direction;
  }

  if (s->speed < SPEED_MIN || s->speed > SPEED_MAX) {
    return false;
  }

  // Dynamic effects have fixed colors, so all of these must be 0
  if (memchr_inv(s->colors, 0, sizeof(s->colors))) {
    return false;
  }

  switch (s->effect) {
    case INFINITY_MIRROR_WAVE:
      return s->direction == INFINITY_MIRROR_RIGHT || s->direction == INFINITY_MIRROR_LEFT;
    case INFINITY_MIRROR_BREATHING:
    case INFINITY_MIRROR_NEON:
    case INFINITY_MIRROR_SNAKE:
    case INFINITY_MIRROR_LIGHTNING:
    case INFINITY_MIRROR_STACK:
    case INFINITY_MIRROR_MOTION_POINT:
    case INFINITY_MIRROR_ZOOM:
      return s->direction == INFINITY_MIRROR_RIGHT;
    default:
      return false;
  }
}

static int infinity_mirror_apply_static(const struct infinity_mirror_state* s) {
  const u8 led[16] = {0x10, 0, 0, 0, 0, 0, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0x55, 0x15};
  int ret = acer_gaming_call(ACER_SET_GAMING_LED, led, sizeof(led));
  if (ret) {
    return ret;
  }

  const u8 backlight[16] = {[2] = s->brightness, [8] = 0x03, [9] = 0x02};
  ret = acer_gaming_call(ACER_SET_GAMING_KB_BACKLIGHT, backlight, sizeof(backlight));
  if (ret) {
    return ret;
  }

  for (int i = 0; i < INFINITY_MIRROR_ZONE_COUNT; i++) {
    const u8* rgb = s->colors[i];
    const u8 zone[8] = {0x00, rgb[0], rgb[1], rgb[2], 0x08, 1 << i};
    ret = acer_gaming_call(ACER_SET_GAMING_RGB_KB, zone, sizeof(zone));
    if (ret) {
      return ret;
    }
  }

  return 0;
}

static int infinity_mirror_apply_dynamic(const struct infinity_mirror_state* s) {
  u8 backlight[16] = {
    [0] = s->effect,
    [1] = s->speed,
    [2] = s->brightness,
    [4] = s->direction,
    [8] = 0x03,
    [9] = 0x02,
  };

  if (s->effect != INFINITY_MIRROR_NEON && s->effect != INFINITY_MIRROR_WAVE) {
    backlight[6] = 0xae;
    backlight[7] = 0xc7;
  }

  return acer_gaming_call(ACER_SET_GAMING_KB_BACKLIGHT, backlight, sizeof(backlight));
}

static int infinity_mirror_apply(const struct infinity_mirror_state* s) {
  guard(mutex)(&wmi_mutex);

  if (s->effect == INFINITY_MIRROR_STATIC) {
    return infinity_mirror_apply_static(s);
  } else {
    return infinity_mirror_apply_dynamic(s);
  }
}

static ssize_t
infinity_mirror_write(struct file* file, const char __user* buf, size_t len, loff_t* ppos) {
  struct infinity_mirror_state state;

  if (len != sizeof(state)) {
    return -EINVAL;
  }

  if (copy_from_user(&state, buf, sizeof(state))) {
    return -EFAULT;
  }

  if (!infinity_mirror_valid(&state)) {
    return -EINVAL;
  }

  int ret = infinity_mirror_apply(&state);
  return ret ? ret : len;
}

static const struct file_operations infinity_mirror_fops = {
  .owner = THIS_MODULE,
  .write = infinity_mirror_write,
};

static struct miscdevice infinity_mirror_dev = {
  .minor = MISC_DYNAMIC_MINOR,
  .name = "predator-infinity-mirror",
  .fops = &infinity_mirror_fops,
  .mode = 0222,
};

/* --------------------------------- Module --------------------------------- */

static int __init predator_leds_init(void) {
  if (!wmi_has_guid(ACER_GAMING_GUID)) {
    return -ENODEV;
  }

  int ret = misc_register(&base_logo_dev);
  if (ret) {
    return ret;
  }

  ret = misc_register(&infinity_mirror_dev);
  if (ret) {
    misc_deregister(&base_logo_dev);
  }

  return ret;
}

static void __exit predator_leds_exit(void) {
  misc_deregister(&infinity_mirror_dev);
  misc_deregister(&base_logo_dev);
}

module_init(predator_leds_init);
module_exit(predator_leds_exit);

MODULE_AUTHOR("dolfun");
MODULE_DESCRIPTION("Acer Predator laptop RGB via Acer gaming WMI");
MODULE_LICENSE("GPL");
MODULE_VERSION(PREDATOR_LEDS_VERSION);
MODULE_ALIAS("wmi:" ACER_GAMING_GUID);