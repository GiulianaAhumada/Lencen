
odoo.define('custom_file_splitter.file_splitter', function (require) {
    "use strict";

    var FormController = require('web.FormController');
    var Dialog = require('web.Dialog');
    var core = require('web.core');
    alert("hola");
    FormController.include({
        custom_events: _.extend({}, FormController.prototype.custom_events, {
            file_split: '_onFileSplit',
        }),

        _onFileSplit: function () {
            var self = this;
            var $fileInput = this.$('input[name="file_input"]');
            var file = $fileInput[0].files[0];

            if (file) {
                var fileSize = file.size / (1024 * 1024); // Convert to MB
                if (fileSize <= 100) {
                    this._downloadFile(file);
                } else {
                    this._splitAndDownload(file);
                }
            }
        },

        _downloadFile: function (file) {
            var link = document.createElement("a");
            link.href = URL.createObjectURL(file);
            link.download = file.name;
            link.click();
        },

        _splitAndDownload: function (file) {
            var self = this;
            var chunkSize = 100 * 1024 * 1024; // 100 MB
            var totalChunks = Math.ceil(file.size / chunkSize);
            var offset = 0;
            var chunkIndex = 1;

            while (offset < file.size) {
                var chunk = file.slice(offset, offset + chunkSize);
                var chunkBlob = new Blob([chunk], { type: "application/octet-stream" });

                var fileName = file.name + "_part" + chunkIndex + ".txt";
                self._downloadFile(chunkBlob, fileName);

                offset += chunkSize;
                chunkIndex++;
            }
        },
    });
});
