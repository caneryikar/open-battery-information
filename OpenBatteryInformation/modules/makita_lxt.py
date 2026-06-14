from tkinter import ttk
from tkinter import messagebox
import tkinter as tk
import time

def get_display_name():
    return "Makita LXT"


# --- Frame helpers (rosvall/makita-lxt-protocol, basic_info_cmd.md) ----------
# The 32-byte basic-info frame is nibble-oriented, least-significant-nibble
# first (nibble 0 = low 4 bits of byte 0). Checksums:
#   checksum(lo..hi) = min(sum(nibbles), 0xFF) & 0x0F
#   n41 = cksum(0..15)  -> high nibble of byte 20
#   n42 = cksum(16..31) -> low  nibble of byte 21
#   n43 = cksum(32..40) -> high nibble of byte 21   (covers capacity + failure)
def _nib(frame, i):
    b = frame[i // 2]
    return (b & 0x0F) if (i % 2 == 0) else (b >> 4)


def _set_nib(frame, i, val):
    b = frame[i // 2]
    if i % 2 == 0:
        frame[i // 2] = (b & 0xF0) | (val & 0x0F)
    else:
        frame[i // 2] = (b & 0x0F) | ((val & 0x0F) << 4)


def _cksum(frame, lo, hi):
    return min(sum(_nib(frame, i) for i in range(lo, hi + 1)), 0xFF) & 0x0F


def _checksums_valid(frame):
    return (_nib(frame, 41) == _cksum(frame, 0, 15) and
            _nib(frame, 42) == _cksum(frame, 16, 31) and
            _nib(frame, 43) == _cksum(frame, 32, 40))

# Command Definitions
MODEL_CMD           = [0x01, 0x02, 0x10, 0xCC, 0xDC, 0x0C]
READ_DATA_REQUEST   = [0x01, 0x04, 0x1D, 0xCC, 0xD7, 0x00, 0x00, 0xFF]
TESTMODE_CMD        = [0x01, 0x03, 0x09, 0x33, 0xD9, 0x96, 0xA5]
LEDS_ON_CMD         = [0x01, 0x02, 0x09, 0x33, 0xDA, 0x31]
LEDS_OFF_CMD        = [0x01, 0x02, 0x09, 0x33, 0xDA, 0x34]
RESET_ERROR_CMD     = [0x01, 0x02, 0x09, 0x33, 0xDA, 0x04]
ROMID_CHARGER_CMD   = [0x01, 0x02, 0x28, 0x33, 0xF0, 0x00]
CHARGER_CMD         = [0x01, 0x02, 0x20, 0xCC, 0xF0, 0x00]
READ_MSG_CMD        = [0x01, 0x02, 0x28, 0x33, 0xAA, 0x00]
CLEAR_CMD           = [0x01, 0x02, 0x00, 0xCC, 0xF0, 0x00]
STORE_CMD           = [0x01, 0x02, 0x00, 0x33, 0x55, 0xA5]
CLEAN_FRAME_CMD     = [0x01, 0x22, 0x00, 0x33, 0x33, 0x0F, 0x00, 0xF1, 0x26, 0xBD, 0x13, 0x14, 0x58, 0x00, 0x00, 0x94, 0x94, 0x40, 0x21, 0xD0, 0x80, 0x02, 0x4E, 0x23, 0xD0, 0x8E, 0x45, 0x60, 0x1A, 0x00, 0x03, 0x02, 0x02, 0x0E, 0x20, 0x00, 0x30, 0x01, 0x83]


# Commands specific to the F0513 version
F0513_VCELL_1_CMD   = [0x01, 0x01, 0x02, 0xCC, 0x31]
F0513_VCELL_2_CMD   = [0x01, 0x01, 0x02, 0xCC, 0x32]
F0513_VCELL_3_CMD   = [0x01, 0x01, 0x02, 0xCC, 0x33]
F0513_VCELL_4_CMD   = [0x01, 0x01, 0x02, 0xCC, 0x34]
F0513_VCELL_5_CMD   = [0x01, 0x01, 0x02, 0xCC, 0x35]
F0513_TEMP_CMD      = [0x01, 0x01, 0x02, 0xCC, 0x52]
F0513_MODEL_CMD     = [0x01, 0x00, 0x02, 0x31]
F0513_VERSION_CMD   = [0x01, 0x00, 0x02, 0x32]
F0513_TESTMODE_CMD  = [0x01, 0x01, 0x00, 0xCC, 0x99]

initial_data = {
    "Model": "",
    "Charge count*": "",
    "State": "",
    "Status code": "",
    "Pack Voltage": "",
    "Cell 1 Voltage": "",
    "Cell 2 Voltage": "",
    "Cell 3 Voltage": "",
    "Cell 4 Voltage": "",
    "Cell 5 Voltage": "",
    "Cell Voltage Difference": "",
    "Temperature Sensor 1": "",
    "Temperature Sensor 2": "",
    "ROM ID": "",
    "Manufacturing date": "",
    "Battery message": "",
    "Capacity": "",
    "Battery type": "",
}

class ModuleApplication(tk.Frame):
    def __init__(self, parent, interface_module=None, obi_instance=None):
        super().__init__(parent)
        self.parent = parent
        self.interface = None
        self.interface_module = interface_module
        self.obi_instance = obi_instance
        self.command_version = None
        self.battery_present = False
        self.create_widgets()

    def set_interface(self, interface_instance):
        self.interface = interface_instance

    def create_widgets(self):
        label = tk.Label(self, text=get_display_name(), font=('Helvetica', 16))
        label.pack(pady=20)

        columns_frame = tk.Frame(self)
        columns_frame.pack(fill='both', expand=True, padx=20, pady=10)

        columns_frame.grid_columnconfigure(0, weight=1)
        column_frame = tk.LabelFrame(columns_frame, text="Read data")
        column_frame.grid(row=0, column=0, sticky='nsew', padx=10, pady=10)

        # Store buttons in a list for easy management
        self.buttons = []

        button1 = tk.Button(column_frame, text="Read battery model", command=self.on_read_static_click)
        button1.pack(pady=10)
        button1.config(width=20)
        self.buttons.append(button1)

        button2 = tk.Button(column_frame, text="Read battery data", command=self.on_read_data_click, state=tk.DISABLED)
        button2.pack(pady=10)
        button2.config(width=20)
        self.buttons.append(button2)

        columns_frame.grid_columnconfigure(1, weight=1)
        column_frame = tk.LabelFrame(columns_frame, text="Function test")
        column_frame.grid(row=0, column=1, sticky='nsew', padx=10, pady=10)

        button3 = tk.Button(column_frame, text="LED test ON", command=self.on_all_leds_on_click, state=tk.DISABLED)
        button3.pack(pady=10)
        button3.config(width=20)
        self.buttons.append(button3)

        button4 = tk.Button(column_frame, text="LED test OFF", command=self.on_all_leds_off_click, state=tk.DISABLED)
        button4.pack(pady=10)
        button4.config(width=20)
        self.buttons.append(button4)

        columns_frame.grid_columnconfigure(2, weight=1)
        column_frame = tk.LabelFrame(columns_frame, text="Reset battery")
        column_frame.grid(row=0, column=2, sticky='nsew', padx=10, pady=10)

        button5 = tk.Button(column_frame, text="Clear errors", command=self.on_reset_errors_click, state=tk.DISABLED)
        button5.pack(pady=10)
        button5.config(width=20)
        self.buttons.append(button5)

        button6 = tk.Button(column_frame, text="Reset battery message", command=self.on_reset_message_click, state=tk.DISABLED)
        button6.pack(pady=10)
        button6.config(width=20)
        self.buttons.append(button6)

        # --- Edit battery -------------------------------------------------
        edit_frame = tk.LabelFrame(self, text="Edit battery")
        edit_frame.pack(pady=5, padx=20, fill='x')
        self.edit_entries = {}

        def _add_edit_row(row, label, key, editable):
            tk.Label(edit_frame, text=label).grid(row=row, column=0, sticky='w', padx=8, pady=3)
            entry = tk.Entry(edit_frame, width=24)
            entry.grid(row=row, column=1, sticky='w', padx=8, pady=3)
            entry.config(state=tk.NORMAL if editable else 'readonly')
            self.edit_entries[key] = (entry, editable)

        _add_edit_row(0, "Model (read-only):", "Model", False)
        _add_edit_row(1, "Capacity (Ah):", "Capacity", True)
        _add_edit_row(2, "Cycle count:", "Cycle count", True)
        _add_edit_row(3, "Manufacturing date (read-only):", "Manufacturing date", False)

        write_button = tk.Button(edit_frame, text="Write changes",
                                 command=self.on_edit_write_click, state=tk.DISABLED)
        write_button.grid(row=4, column=0, columnspan=2, pady=8)
        write_button.config(width=20)
        self.buttons.append(write_button)

        note = tk.Label(edit_frame, justify='left', fg='#777',
                        text="Capacity and cycle count are writable. Model and manufacturing date\n"
                             "are read-only (model is a separate string; the date is encoded in the\n"
                             "read-only ROM ID). Writing modifies the BMS and can LOCK the pack.")
        note.grid(row=5, column=0, columnspan=2, sticky='w', padx=8, pady=(0, 6))

        tree_frame = tk.Frame(self)
        tree_frame.pack(pady=20, padx=20, fill='both', expand=True)

        tree_scroll_y = tk.Scrollbar(tree_frame, orient="vertical")
        tree_scroll_y.pack(side="right", fill="y")

        self.tree = ttk.Treeview(
            tree_frame, 
            columns=("Value"), 
            yscrollcommand=tree_scroll_y.set,
        )
        
        tree_scroll_y.config(command=self.tree.yview)

        self.tree.heading("#0", text="Parameter")
        self.tree.heading("Value", text="Value")

        self.tree.tag_configure('evenrow', background='lightgrey', foreground="black")
        self.tree.tag_configure('oddrow', background='white', foreground="black")

        self.tree.pack(pady=1, padx=1, fill='both', expand=True)

        button_frame = tk.Frame(self)
        button_frame.pack(pady=1, padx=1, anchor='center')

        copy_button = tk.Button(button_frame, text="Copy", command=self.copy_to_clipboard)
        copy_button.pack(side="left", padx=5)

        clear_button = tk.Button(button_frame, text="Clear", command=self.clear_data)
        clear_button.pack(side="left", padx=5)

        button_frame.pack(expand=True)

        self.pack(fill='both', expand=True)

        self.insert_battery_data(initial_data)

    def enable_all_buttons(self):
        """Enable all buttons."""
        for button in self.buttons:
            button.config(state=tk.NORMAL)
    
    def get_model(self):
        try:
            response = self.interface.request(MODEL_CMD)
            model = response[2:9].decode('utf-8')
            self.enable_all_buttons()
            self.command_version = ""
            return model
        except Exception as e:
            raise e

    def get_f0513_model(self):
        try:
            # This is currently handled in the interface as there were timing issues. TODO
            #self.interface.request(F0513_TESTMODE_CMD)
            response = self.interface.request(F0513_MODEL_CMD)
            self.interface.request(CLEAR_CMD)
            self.command_version = "F0513"
            messagebox.showwarning("Limited", "This model only supports diagnostics")
            self.buttons[1].config(state=tk.NORMAL)
            return (f"BL{response[2]:X}{response[3]:X}")
        except Exception as e:
            raise e
    def nibble_swap(self, byte):
        upper_nibble = (byte & 0xF0) >> 4  # Extract the upper nibble and shift right by 4 bits
        lower_nibble = (byte & 0x0F) << 4  # Extract the lower nibble and shift left by 4 bits
        swapped_byte = upper_nibble | lower_nibble  # Combine the nibbles
        return swapped_byte

    def on_read_static_click(self):
        commands = [self.get_model, self.get_f0513_model]

        if not self.interface:
            tk.messagebox.showerror("Error", "No interface selected. Please select and connect an interface from the sidebar.")
            return
        try:
            response = self.interface.request(READ_MSG_CMD)
            rom_id = ' '.join(f'{byte:02X}' for byte in response[2:10])
            raw_msg = ' '.join(f'{byte:02X}' for byte in response[10:42])
            swapped_bytes = bytearray([self.nibble_swap(response[37]), self.nibble_swap(response[36])])[::-1]
            charge_count = int.from_bytes(swapped_bytes, byteorder='big')
            charge_count = charge_count & 0x0FFF
            lock_nibble = response[30] & 0x0F
            error_byte = response[29]
            if lock_nibble > 0:
                lock_status = "LOCKED"
            else:
                lock_status = "UNLOCKED"
            data = {"ROM ID": rom_id,
                    "Battery message": raw_msg,
                    "Charge count*": charge_count,
                    "State": lock_status,
                    "Status code": f'{error_byte:02X}',
                    "Manufacturing date": f'{response[4]:02}/{response[3]:02}/20{response[2]:02}',
                    "Capacity": f'{self.nibble_swap(response[26])/10}Ah',
                    "Battery type": self.nibble_swap(response[21]),
            }
            self.insert_battery_data(data)
            self.battery_present = True
            # Pre-fill the Edit battery fields with current values
            self._set_edit_field("Capacity", self.nibble_swap(response[26]) / 10)
            self._set_edit_field("Cycle count", charge_count)
            self._set_edit_field("Manufacturing date",
                                 f'{response[4]:02}/{response[3]:02}/20{response[2]:02}')
        except ConnectionError as e:
            tk.messagebox.showerror("Connection Error", f"Could not communicate with the battery:\n\n{e}")
            return
        except (IndexError, ValueError) as e:
            tk.messagebox.showerror("Data Error", f"Received an unexpected response while reading battery info:\n\n{type(e).__name__}: {e}")
            return
        except Exception as e:
            tk.messagebox.showerror("Error", f"Failed to read battery static data:\n\n{type(e).__name__}: {e}")
            return

        for command in commands:

            try:
                model = command()

                data = {"Model": model}
                self.insert_battery_data(data)
                self._set_edit_field("Model", model)
                return

            except Exception as e:
                last_exception = e

        tk.messagebox.showerror("Unsupported Battery", f"Battery is present but the model is not supported.\n\nLast error: {last_exception}")

    def on_read_data_click(self):
        if not self.interface:
            tk.messagebox.showerror("Error", "No interface selected. Please select and connect an interface from the sidebar.")
            return

        try:
            if self.command_version == 'F0513':
                self.interface.request(CLEAR_CMD)
                self.interface.request(CLEAR_CMD)
                cell1 = self.interface.request(F0513_VCELL_1_CMD)
                cell2 = self.interface.request(F0513_VCELL_2_CMD)
                cell3 = self.interface.request(F0513_VCELL_3_CMD)
                cell4 = self.interface.request(F0513_VCELL_4_CMD)
                cell5 = self.interface.request(F0513_VCELL_5_CMD)
                temp = self.interface.request(F0513_TEMP_CMD)
                v_cell1 = int.from_bytes(cell1[2:4], byteorder='little') / 1000
                v_cell2 = int.from_bytes(cell2[2:4], byteorder='little') / 1000
                v_cell3 = int.from_bytes(cell3[2:4], byteorder='little') / 1000
                v_cell4 = int.from_bytes(cell4[2:4], byteorder='little') / 1000
                v_cell5 = int.from_bytes(cell5[2:4], byteorder='little') / 1000
                voltages = [v_cell1,v_cell2,v_cell3,v_cell4,v_cell5]
                v_pack = sum(voltages)
                v_diff = round(max(voltages) - min(voltages), 2)
                t_cell = int.from_bytes(temp[2:4], byteorder='little') / 100
                t_mosfet = ""
            else:
                response = self.interface.request(READ_DATA_REQUEST)
                v_pack = int.from_bytes(response[2:4], byteorder='little') / 1000
                v_cell1 = int.from_bytes(response[4:6], byteorder='little') / 1000
                v_cell2 = int.from_bytes(response[6:8], byteorder='little') / 1000
                v_cell3 = int.from_bytes(response[8:10], byteorder='little') / 1000
                v_cell4 = int.from_bytes(response[10:12], byteorder='little') / 1000
                v_cell5 = int.from_bytes(response[12:14], byteorder='little') / 1000
                voltages = [v_cell1,v_cell2,v_cell3,v_cell4,v_cell5]
                v_diff = round(max(voltages) - min(voltages), 2)
                t_cell = int.from_bytes(response[16:18], byteorder='little') / 100
                t_mosfet = int.from_bytes(response[18:20], byteorder='little') / 100

            battery_data = {
                "Pack Voltage": v_pack,
                "Cell 1 Voltage": v_cell1,
                "Cell 2 Voltage": v_cell2,
                "Cell 3 Voltage": v_cell3,
                "Cell 4 Voltage": v_cell4,
                "Cell 5 Voltage": v_cell5,
                "Cell Voltage Difference": v_diff,
                "Temperature Sensor 1": t_cell,
                "Temperature Sensor 2": t_mosfet
            }

            self.insert_battery_data(battery_data)

        except ConnectionError as e:
            tk.messagebox.showerror("Connection Error", f"Lost communication while reading battery data:\n\n{e}")
        except (IndexError, ValueError) as e:
            tk.messagebox.showerror("Data Error", f"Received an unexpected response while reading battery data:\n\n{type(e).__name__}: {e}")
        except Exception as e:
            tk.messagebox.showerror("Error", f"Failed to read battery data:\n\n{type(e).__name__}: {e}")

    def on_all_leds_on_click(self):
        if not self.interface:
            tk.messagebox.showerror("Error", "No interface selected. Please select and connect an interface from the sidebar.")
            return

        try:
            self.interface.request(TESTMODE_CMD)
            self.interface.request(LEDS_ON_CMD)

        except ConnectionError as e:
            tk.messagebox.showerror("Connection Error", f"Lost communication while turning LEDs on:\n\n{e}")
        except Exception as e:
            tk.messagebox.showerror("Error", f"Failed to turn LEDs on:\n\n{type(e).__name__}: {e}")

    def on_all_leds_off_click(self):
        if not self.interface:
            tk.messagebox.showerror("Error", "No interface selected. Please select and connect an interface from the sidebar.")
            return

        try:
            if self.command_version == 'F0513':
                self.interface.request(F0513_TESTMODE_CMD)
            else:
                self.interface.request(TESTMODE_CMD)

            self.interface.request(LEDS_OFF_CMD)

        except ConnectionError as e:
            tk.messagebox.showerror("Connection Error", f"Lost communication while turning LEDs off:\n\n{e}")
        except Exception as e:
            tk.messagebox.showerror("Error", f"Failed to turn LEDs off:\n\n{type(e).__name__}: {e}")

    def on_reset_errors_click(self):
        if not self.interface:
            tk.messagebox.showerror("Error", "No interface selected. Please select and connect an interface from the sidebar.")
            return

        try:
            self.interface.request(TESTMODE_CMD)
            self.interface.request(RESET_ERROR_CMD)

        except ConnectionError as e:
            tk.messagebox.showerror("Connection Error", f"Lost communication while resetting errors:\n\n{e}")
        except Exception as e:
            tk.messagebox.showerror("Error", f"Failed to reset errors:\n\n{type(e).__name__}: {e}")

    def _read_frame(self):
        """Return the 32-byte basic-info frame as a bytearray."""
        response = self.interface.request(READ_MSG_CMD)
        return bytearray(response[10:42])

    def _write_frame(self, frame):
        """Write a 32-byte frame to the BMS and commit it.

        Uses a single firmware command (0x40) so the Arduino holds ENABLE high
        across the whole test-mode -> charger -> program -> store sequence.
        Sending these as separate USB commands lets ENABLE drop between steps,
        which clears the battery's test/program state so the write never
        commits. Requires ArduinoOBI firmware >= 0.3.0.
        """
        if len(frame) != 32:
            raise ValueError("frame must be 32 bytes")
        try:
            major, minor = (int(x) for x in self.interface.get_version().split('.')[:2])
            if (major, minor) < (0, 3):
                raise RuntimeError(
                    "Writing requires ArduinoOBI firmware >= 0.3.0 (combined-write "
                    "command). Please re-flash the Arduino with the updated firmware.")
        except (AttributeError, ValueError):
            pass  # interface without parseable version info; proceed
        write_cmd = [0x01, len(frame), 0x00, 0x40] + list(frame)
        self.interface.request(write_cmd)

    def on_reset_message_click(self):
        if not self.interface:
            tk.messagebox.showerror("Error", "No interface selected. Please select and connect an interface from the sidebar.")
            return

        try:
            # Implements the documented flow: read the battery's own frame,
            # clear the failure-code nibble, fix the affected checksum, write
            # it back. (Replaces the previous hard-coded CLEAN_FRAME_CMD.)
            if not messagebox.askyesno(
                    "Confirm write",
                    "This re-writes the battery's stored frame. An interrupted "
                    "or incorrect write can LOCK the BMS.\n\nProceed?"):
                return

            frame = self._read_frame()
            if not _checksums_valid(frame):
                messagebox.showerror("Aborted", "Read frame checksums invalid; not writing.")
                return

            # Failure code = nibble 40 (low nibble of byte 20). It is covered
            # only by checksum n43 (cksum of nibbles 32..40), so recompute just
            # n43 -- a minimal-diff write is the lowest-risk path.
            _set_nib(frame, 40, 0)
            _set_nib(frame, 43, _cksum(frame, 32, 40))
            self._write_frame(frame)

            back = self._read_frame()
            if _nib(back, 40) == 0 and _checksums_valid(back):
                messagebox.showinfo("Done", "Battery message reset (failure code cleared).\n"
                                            "Re-seat the battery to exit test mode.")
            else:
                messagebox.showwarning("Check", "Write sent but read-back still shows a failure code.")

        except ConnectionError as e:
            tk.messagebox.showerror("Connection Error", f"Lost communication while resetting battery message:\n\n{e}")
        except Exception as e:
            tk.messagebox.showerror("Error", f"Failed to reset battery message:\n\n{type(e).__name__}: {e}")

    def _set_edit_field(self, key, value):
        entry, editable = self.edit_entries[key]
        entry.config(state=tk.NORMAL)
        entry.delete(0, tk.END)
        entry.insert(0, str(value))
        if not editable:
            entry.config(state='readonly')

    def on_edit_write_click(self):
        if not self.interface:
            tk.messagebox.showerror("Error", "No interface selected. Please select and connect an interface from the sidebar.")
            return

        if self.command_version == 'F0513':
            messagebox.showwarning("Unsupported", "Editing is not supported on F0513-based batteries (diagnostics only).")
            return

        # Parse the editable fields
        try:
            cap_ah = float(self.edit_entries["Capacity"][0].get())
            cycle = int(self.edit_entries["Cycle count"][0].get())
        except ValueError:
            messagebox.showerror("Invalid input", "Capacity must be a number (Ah) and cycle count an integer.")
            return
        cap_val = round(cap_ah * 10)
        if not (0 < cap_val < 256):
            messagebox.showerror("Invalid input", "Capacity out of range (0.1 - 25.5 Ah).")
            return
        if not (0 <= cycle <= 0x0FFF):
            messagebox.showerror("Invalid input", "Cycle count out of range (0 - 4095).")
            return

        if not messagebox.askyesno(
                "Confirm write",
                "This re-writes the battery's stored frame (capacity + cycle count).\n"
                "An interrupted or incorrect write can LOCK the BMS.\n\nProceed?"):
            return

        try:
            frame = self._read_frame()
            if not _checksums_valid(frame):
                messagebox.showerror("Aborted", "Read frame checksums invalid; not writing.")
                return

            # Capacity: byte 16 (nibble-swapped). Covered only by checksum n43.
            frame[16] = self.nibble_swap(cap_val)
            _set_nib(frame, 43, _cksum(frame, 32, 40))

            # Cycle count: 12-bit value in nibbles 53 (bits 8-11), 54 (bits 4-7),
            # 55 (bits 0-3). Nibble 52 (bit-12 flag) is left untouched. Covered
            # only by checksum n63.
            _set_nib(frame, 53, (cycle >> 8) & 0x0F)
            _set_nib(frame, 54, (cycle >> 4) & 0x0F)
            _set_nib(frame, 55, cycle & 0x0F)
            _set_nib(frame, 63, _cksum(frame, 48, 61))

            self._write_frame(frame)

            # Verify via read-back
            back = self._read_frame()
            back_cycle = ((self.nibble_swap(back[26]) << 8) | self.nibble_swap(back[27])) & 0x0FFF
            if (_checksums_valid(back) and back[16] == frame[16] and back_cycle == cycle):
                messagebox.showinfo(
                    "Done",
                    f"Wrote capacity={self.nibble_swap(back[16]) / 10}Ah, cycle={back_cycle}.\n"
                    "Re-seat the battery to exit test mode.")
            else:
                messagebox.showwarning("Check", "Write sent but read-back does not match. "
                                                 "Check the State field for LOCKED.")

        except ConnectionError as e:
            tk.messagebox.showerror("Connection Error", f"Lost communication while writing battery data:\n\n{e}")
        except Exception as e:
            tk.messagebox.showerror("Error", f"Failed to write battery data:\n\n{type(e).__name__}: {e}")

    def insert_battery_data(self, data):
        for idx, (parameter, value) in enumerate(data.items()):
            item_id = None
            for item in self.tree.get_children():
                if self.tree.item(item, "text") == parameter:
                    item_id = item
                    break

            if item_id:
                self.tree.item(item_id, values=(value,))
            else:
                if idx % 2 == 0:
                    self.tree.insert("", "end", text=parameter, values=(value,), tags=('evenrow',))
                else:
                    self.tree.insert("", "end", text=parameter, values=(value,), tags=('oddrow',))

    def copy_to_clipboard(self):
        selected_items = self.tree.selection()
        if not selected_items:
            messagebox.showwarning("No Selection", "No rows selected to copy!")
            return

        rows = []
        for item in selected_items:
            values = self.tree.item(item, 'values')
            row_text = '\t'.join(values)
            rows.append(row_text)

        self.parent.clipboard_clear()
        self.parent.clipboard_append('\n'.join(rows))
        messagebox.showinfo("Copied", "Selected rows have been copied to the clipboard.")

    def clear_data(self):
        self.insert_battery_data(initial_data)