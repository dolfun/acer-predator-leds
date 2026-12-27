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

enum acer_gaming_method {
  ACER_SET_GAMING_LED_BEHAVIOR = 10,
  ACER_SET_GAMING_LED_COLOR = 12,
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

/* --------------------------------- Module --------------------------------- */

static int __init predator_leds_init(void) {
  if (!wmi_has_guid(ACER_GAMING_GUID)) {
    return -ENODEV;
  }

  return misc_register(&base_logo_dev);
}

static void __exit predator_leds_exit(void) {
  misc_deregister(&base_logo_dev);
}

module_init(predator_leds_init);
module_exit(predator_leds_exit);

MODULE_AUTHOR("dolfun");
MODULE_DESCRIPTION("Acer Predator laptop RGB via Acer gaming WMI");
MODULE_LICENSE("GPL");
MODULE_VERSION(PREDATOR_LEDS_VERSION);
