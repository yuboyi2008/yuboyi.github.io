# 31duuv.com 询盘接收器 · 阶段 1

目录内的 worker.js 和 wrangler.toml 为部署源。根目录 worker.mjs 只负责兼容旧入口。GitHub Pages 仅托管静态文件。测试后端 tests/server.mjs 只绑定本机，严禁部署。

## 先验证再切换

1. 仓库根目录执行下列命令。测试使用保留域名、虚构资料和拦截的上游。最后一项仅检查打包。

       npm install --prefix qa/cf --no-audit --no-fund wrangler@4.177.0
       node tests/workerd.cjs
       node tests/quote-v2.cjs
       py -3.13 tests/quote-stage1.py
       py -3.13 tests/verify.py
       py -3.13 tests/guide.py
       py -3.13 tests/whatsapp.py
       node qa/cf/node_modules/wrangler/bin/wrangler.js deploy --dry-run --config workers/quote-api/wrangler.toml --outdir qa/worker-build

2. 正式切流前保留站点原版本、当前 Worker 版本和路由。核实 Cloudflare 账号、31duuv.com 区域、根域和 www 均已代理、没有重叠路由、WAF 频率控制和个人信息告知已就绪。仅开放这两个 HTTPS 来源。CORS 不能鉴别脚本机器人。
3. 使用已授权的 Cloudflare 会话，先在隔离环境接通指定测试收件人。以下为部署步骤示例，需在确认的环境操作。已有同名服务先核对绑定，首次创建使用无正式路由的部署或控制台创建空服务。不要把密钥值写进命令、Git、页面或聊天。

       npx wrangler@4.177.0 whoami
       npx wrangler@4.177.0 secret put WECOM_WEBHOOK_URL --config workers/quote-api/wrangler.toml
       npx wrangler@4.177.0 deploy --keep-vars --config workers/quote-api/wrangler.toml

4. 逐项验证测试回执、路由和实际收件，获准后再切正式渠道和前端。两个域名只挂 /api/quote 路由。静态发布仅选前端文件，先上资源再上 index.html，沿用现有站点审核流程。不要整仓覆盖线上分支。先保持线上 WhatsApp 版本，确认真实收件后再启用候选页的 worker 模式。
5. 回退先恢复原静态版本，或在 inquiry.js 前指定 window.QUOTE_MODE='whatsapp' 后刷新缓存。独立还原 Worker 版本与两条路由。验证旧稿能打开、无 POST、型号和数量正确。禁止重放真实询盘。

## 配置与回执

| 配置 | 行为 |
|---|---|
| WECOM_WEBHOOK_URL | 指定企业微信群机器人的 HTTPS 地址，主机 qyapi.weixin.qq.com。Markdown 的 errcode 必须为 0。超过 4096 字节跳过该通道，防止截断清单。建议配置第二通道。|
| RESEND_API_KEY、NOTIFY_TO_EMAIL、NOTIFY_FROM_EMAIL | 选配邮件备份。只用已验证的发件域，未配置发件人时默认 leads@31duuv.com。确认返回邮件 ID。|
| CRM_WEBHOOK_URL、CRM_WEBHOOK_SECRET | 必须成对配置，只允许 ai.31du.com 的 HTTPS 地址。后台接收端路径为 https://ai.31du.com/api/commerce/webhooks/quote。先核验实际路由和回执，在密钥管理中设置至少 32 个字符的独立随机密钥。|
| TURNSTILE_SECRET | 一旦设置即要求有效验证。在前端 inquiry.js 前配套设置公开的 window.TURNSTILE_SITE_KEY，核验两域名和 CSP。|
| REPLY_HOURS | 后台批准的正整数小时。未设置时不承诺时效。测试夹具中的 18、12 仅为断言样例。|
| window.QUOTE_API_URL、window.QUOTE_TIMEOUT_MS | 浏览器公开设置，默认 /api/quote 与 15000 毫秒。仅可改为可信 HTTPS 服务。每次服务端请求限时 6500 毫秒。|

POST application/json，最大 32 KiB。字段为 name、email、whatsapp、country、lang、material、quantity、message、pageUrl、intentType、items、website、turnstileToken。必须提供姓名与至少一种联系方式。website 必须留空。来源页移除查询串，仅保留白名单站点、路径和安全锚点。

- Quote 为普通询价。兼容旧 Cart 请求，送 CRM 时 intentType 为 Quote，entryPoint 为 Cart，items 中每项含 name、model、qty，可带官网 sourceUrl。总数量须相等。
- Free Sample 要求有机型。先确认可行性和运费，打样不承诺免运。
- Distributor 必填目标国家 country、渠道 channelType 和年采购台数 annualQuantity。渠道为 Distributor、Retail、E-commerce、OEM / ODM、Other。
- CRM 接收原始 UTF-8 JSON。X-Quote-Signature 为 sha256= 加 HMAC-SHA256 小写十六进制，签名输入为 X-Quote-Timestamp 的秒数字符串、英文句点和原始正文。Idempotency-Key 等于 leadId。接收端检查时间窗、签名和幂等键，提交事务后返回 HTTP 200 和 {"ok":true,"leadId":"同一单号"}。
- 设置 CRM_REQUIRED 为字符串 true 后，必须由 CRM 正确返回同一个 leadId 才确认收件。CRM 请求超时或 HTTP 异常时，Worker 使用原单号和相同正文再试一次，每次最长 3 秒。不会重发其他通道。业务返回单号错误时视为未确认。该配置需在正式接收端核验后开启。
- 默认通道并发，至少一路确认才返回 200、ok、leadId 与 replyHours。全部拒收为 502，无可用通道为 503。校验错误返回 4xx。前端对非成功、超时或缺回执均保留表单并展示 WhatsApp 草稿链接。用户仍需点击发送。超时可能发生在对方收件之后，请先查重。没有持久队列、跨渠道补投或已读保证。
