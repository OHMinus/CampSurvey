document.getElementById("attendance").addEventListener("click", clickHelper);
document.getElementById("attendances").style.display =  "none";
function clickHelper(e) {
    //不参加 : e.target.value == -1
    //部分参加 : e.target.value == 0
    //参加 : e.target.value == 1
    document.getElementById("forAttendees").style.display = e.target.value >= 0 ? "" : "none";
    document.getElementById("attendances").style.display =  e.target.value == 0 ? "" : "none";
}

document.getElementById('add-item').addEventListener('click', function() {
    // フォーム内のテンプレート（あるいはクローン）を作成し追加
    const container = document.getElementById('items-container');
    const template = container.getElementsByClassName("item")[0]; // 最初の子要素をテンプレートとして使用
    // 現在のアイテム数
    const index = container.children.length;
    let clone_element = template.cloneNode(true);
    clone_element.innerHTML = clone_element.innerHTML.replaceAll(0,index);
    container.appendChild(clone_element);
});