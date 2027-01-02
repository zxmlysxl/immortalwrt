
		/* ---- 中文设备名（仅显示层）----
		   写入独立 option 'remark'，dnsmasq/odhcpd 均不读取该 option，
		   因此中文名不会进入 DNS 解析链路，也不会触发 dnsmasq 的致命错误。
		   name 字段仍保持 ASCII 主机名，DNS 行为零变化。 */
		so = ss.option(form.Value, 'remark',
			_('备注'),
			_('此设备的显示名称，可填写中文，仅用于界面显示，不参与 DNS 解析。'));
		so.rmempty  = true;
		so.write = function(section, value) {
			uci.set('dhcp', section, 'remark', value);
		};
		so.remove = function(section) {
			uci.unset('dhcp', section, 'remark');
		};
